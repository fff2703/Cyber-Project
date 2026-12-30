"""
Runner: отдельный сервис, который запускает код ученика в песочнице

Почему это отдельный сервис, а не часть сервера:
доступ к Docker-сокету равен root-правам на всей машине. Если бы сокет был
у сервера, то захватив сервер, атакующий получил бы всю машину
Поэтому сокет есть только здесь, а у runner всего одна операция:
"запусти этот код с этими входами". Параметры песочницы зашиты в коде ниже,
из запроса берутся только код и входы. Даже захваченный сервер не может
попросить контейнер с --privileged или с диском хоста

Запрос (тот же протокол, что у клиента и сервера):
    {"token": "...", "code": "...", "inputs": ["вход 1", "вход 2"]}
Ответ:
    {"status": "ok", "data": {"results": [{"status", "stdout", "stderr"}, ...]}}

Запуск: python -m runner.runner
"""

import hmac
import json
import logging
import os
import socket
import sys
import threading

from docker.types import LogConfig

from common.protocol import RUNNER_MESSAGE_MAX, ProtocolError, error, ok, recv_message, send_message

log = logging.getLogger("codecell.runner")

SANDBOX_IMAGE = "codecell-sandbox"
CONTAINER_TIMEOUT = 15        # секунд на весь контейнер
MAX_PARALLEL = 3              # сколько песочниц работает одновременно
LOGS_MAX = 1024 * 1024        # больше вывода из контейнера не читаем

CODE_MAX = 10 * 1024
INPUTS_MAX = 20
INPUT_MAX = 4 * 1024

# поля, которые бывают в запросе, всё остальное отклоняется
REQUEST_FIELDS = {"token", "code", "inputs"}

# статусы, которые может вернуть sandbox_main
SANDBOX_STATUSES = ("ok", "error", "timeout")

# параметры песочницы: каждый закрывает конкретную угрозу
SANDBOX_OPTIONS = {
    "network_mode": "none",            # нет сети: ни наружу, ни к серверу
    "read_only": True,                 # файлы образа нельзя менять
    # писать можно только в /tmp: 16 МБ в памяти, запускать оттуда программы нельзя
    # bandit B108: это /tmp внутри одноразового контейнера: отдельный tmpfs, не /tmp хоста
    "tmpfs": {"/tmp": "size=16m,noexec,nosuid"},  # nosec B108
    "mem_limit": "128m",               # не съест память машины
    "memswap_limit": "128m",           # и swap тоже
    "nano_cpus": 500_000_000,          # половина одного ядра
    "pids_limit": 64,                  # fork-бомба упрётся в лимит
    "user": "nobody",                  # не root внутри контейнера
    "cap_drop": ["ALL"],               # никаких особых прав ядра
    "security_opt": ["no-new-privileges"],  # и получить их нельзя
    "init": True,                      # маленький init убирает зависшие процессы
    # Docker хранит не больше 1 МБ вывода контейнера
    "log_config": LogConfig(type="json-file", config={"max-size": "1m"}),
}


def validate_request(request, token):
    """
    Проверяет запрос сервера
    Возвращает (code, inputs)
    PermissionError - неверный токен, ValueError - неверные данные
    """
    if not isinstance(request, dict):
        raise ValueError("Request must be an object")

    # токен сравниваем через compare_digest: обычное == по времени ответа
    # подсказывает, сколько первых символов угадано
    given = request.get("token")
    if not isinstance(given, str) or not hmac.compare_digest(given.encode(), token.encode()):
        raise PermissionError("Bad token")

    extra = set(request) - REQUEST_FIELDS
    if extra:
        raise ValueError("Unknown fields: " + ", ".join(sorted(extra)))

    code = request.get("code")
    if not isinstance(code, str) or len(code) > CODE_MAX:
        raise ValueError("Field 'code' must be text up to 10 KB")

    inputs = request.get("inputs")
    if not isinstance(inputs, list) or len(inputs) > INPUTS_MAX:
        raise ValueError("Field 'inputs' must be a list of up to 20 items")
    for text in inputs:
        if not isinstance(text, str) or len(text) > INPUT_MAX:
            raise ValueError("Each input must be text up to 4 KB")

    return code, inputs


def crashed_results(count):
    """Результат, когда контейнер сломался: каждый тест не пройден"""
    return [{"status": "crashed", "stdout": "", "stderr": ""} for _ in range(count)]


def parse_results(raw, count):
    """
    Разбирает JSON из контейнера, при любой ошибке бросает ValueError
    Код ученика мог испортить вывод, поэтому проверяем каждое поле
    """
    data = json.loads(raw)   # json.JSONDecodeError тоже ValueError
    if not isinstance(data, list) or len(data) != count:
        raise ValueError("Wrong number of results")

    results = []
    for item in data:
        if not isinstance(item, dict) or item.get("status") not in SANDBOX_STATUSES:
            raise ValueError("Bad result item")
        if not isinstance(item.get("stdout"), str) or not isinstance(item.get("stderr"), str):
            raise ValueError("Bad result item")
        # берём только наши три поля
        results.append({"status": item["status"], "stdout": item["stdout"], "stderr": item["stderr"]})
    return results


class Runner:

    def __init__(self, docker_client, token):
        """
        docker_client - docker.from_env(), в тестах подменяется фейком
        token         - общий секрет с сервером из .env
        """
        self.docker = docker_client
        self.token = token
        # семафор: не больше MAX_PARALLEL контейнеров одновременно,
        # остальные запросы ждут своей очереди
        self.slots = threading.Semaphore(MAX_PARALLEL)

    def handle(self, request):
        """Один запрос сервера -> один ответ"""
        try:
            code, inputs = validate_request(request, self.token)
        except PermissionError:
            log.warning("Request with a bad token")
            return error("FORBIDDEN", "Bad token")
        except ValueError as e:
            return error("BAD_REQUEST", str(e))
        return ok({"results": self.run(code, inputs)})

    def run(self, code, inputs):
        """Запускает код в новом контейнере, возвращает результат каждого входа"""
        if not inputs:
            return []
        with self.slots:
            return self._run_container(code, inputs)

    def _run_container(self, code, inputs):
        container = None
        try:
            # из запроса в контейнер попадают ТОЛЬКО код и входы,
            # всё остальное берётся из SANDBOX_OPTIONS
            container = self.docker.containers.create(
                SANDBOX_IMAGE,
                environment={"SOLUTION_CODE": code, "TEST_INPUTS": json.dumps(inputs)},
                **SANDBOX_OPTIONS,
            )
            container.start()
            # не успел за CONTAINER_TIMEOUT: wait бросит исключение
            container.wait(timeout=CONTAINER_TIMEOUT)
            raw = self._read_logs(container)
            return parse_results(raw, len(inputs))
        except Exception as e:
            log.warning("Sandbox failed: %s: %s", type(e).__name__, e)
            return crashed_results(len(inputs))
        finally:
            # контейнер удаляется всегда, даже после ошибки или тайм-аута
            # force=True сначала убивает его, если он ещё работает
            if container is not None:
                try:
                    container.remove(force=True)
                except Exception as e:
                    log.warning("Could not remove container: %s", e)

    def _read_logs(self, container):
        """Читает вывод контейнера, но не больше LOGS_MAX байт"""
        data = b""
        for chunk in container.logs(stdout=True, stderr=False, stream=True):
            data += chunk
            if len(data) > LOGS_MAX:
                raise ValueError("Sandbox printed too much")
        return data.decode("utf-8", errors="replace")


def handle_connection(runner, conn):
    """Одно соединение: принять запрос, ответить, закрыть"""
    with conn:
        conn.settimeout(60)
        try:
            request = recv_message(conn, max_size=RUNNER_MESSAGE_MAX)
            if request is None:
                return
            send_message(conn, runner.handle(request))
        except ProtocolError as e:
            send_message(conn, error(e.code, str(e)))
        except OSError as e:
            log.warning("Connection error: %s", e)


def serve(runner, server_sock):
    """Принимает соединения, каждое в своём потоке"""
    while True:
        conn, addr = server_sock.accept()
        threading.Thread(target=handle_connection, args=(runner, conn), daemon=True).start()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    token = os.getenv("RUNNER_TOKEN", "")
    if not token:
        log.error("RUNNER_TOKEN is not set")
        sys.exit(1)

    # импорт здесь: тестам без Docker библиотека docker нужна только для LogConfig
    import docker
    try:
        client = docker.from_env()
    except docker.errors.DockerException as e:
        log.error("Docker is not available (is /var/run/docker.sock mounted?): %s", e)
        sys.exit(1)
    try:
        client.images.get(SANDBOX_IMAGE)
    except docker.errors.ImageNotFound:
        log.error("Image %s not found. Build it: docker compose --profile build build", SANDBOX_IMAGE)
        sys.exit(1)

    # 0.0.0.0 внутри контейнера: снаружи порт не опубликован,
    # к нему можно подключиться только из сети internal
    host = os.getenv("RUNNER_HOST", "0.0.0.0")  # nosec B104
    port = int(os.getenv("RUNNER_PORT", "6000"))
    server_sock = socket.create_server((host, port))
    log.info("Runner listening on %s:%s", host, port)
    serve(Runner(client, token), server_sock)


if __name__ == "__main__":
    main()
