"""
RunnerClient: как сервер просит runner запустить код

Сервер сам Docker не трогает. Он подключается к runner по внутренней сети,
отправляет код и входы тестов и получает то, что напечатал код
Ожидаемые ответы сюда не передаются никогда
"""

import socket

from common.protocol import RUNNER_MESSAGE_MAX, ProtocolError, recv_message, send_message


class RunnerDown(Exception):
    """Runner недоступен или ответил ошибкой: проверить код сейчас нельзя"""


class RunnerClient:

    def __init__(self, host, port, token, timeout=50):
        """
        timeout - сколько секунд ждём ответ: запрос может постоять в очереди
                  runner, а потом ещё до 15 секунд работает контейнер
        """
        self.host = host
        self.port = port
        self.token = token
        self.timeout = timeout

    def run(self, code, inputs):
        """
        Возвращает список {"status", "stdout", "stderr"}, по одному на вход
        При любой проблеме бросает RunnerDown
        """
        if not inputs:
            return []

        request = {"token": self.token, "code": code, "inputs": inputs}
        try:
            # одно соединение на один запрос: просто и без общего состояния между потоками
            with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
                send_message(sock, request)
                response = recv_message(sock, max_size=RUNNER_MESSAGE_MAX)
        except (OSError, ProtocolError) as e:
            # OSError: runner не запущен, сеть, тайм-аут (socket.timeout тоже OSError)
            raise RunnerDown(f"Runner is not available: {e}")

        if response is None or response.get("status") != "ok":
            raise RunnerDown(f"Runner returned an error: {response}")

        results = response.get("data", {}).get("results")
        if not isinstance(results, list) or len(results) != len(inputs):
            raise RunnerDown("Runner returned a bad answer")
        return results
