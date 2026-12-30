"""
Тесты runner без настоящего Docker
Вместо Docker подставляем маленький фейковый объект, который запоминает,
с какими параметрами runner создаёт контейнер, и отдаёт заданный вывод
"""

import json
import threading
import time

import pytest

from runner import runner as runner_module
from runner.runner import MAX_PARALLEL, SANDBOX_IMAGE, SANDBOX_OPTIONS, Runner, validate_request

TOKEN = "test-token"


class FakeContainer:
    def __init__(self, logs=b"", wait_error=None, release=None):
        self.logs_bytes = logs
        self.wait_error = wait_error
        self.release = release  # если задан, wait ждёт его
        self.removed = False

    def start(self):
        pass

    def wait(self, timeout):
        if self.release is not None:
            self.release.wait(5)
        if self.wait_error is not None:
            raise self.wait_error
        return {"StatusCode": 0}

    def logs(self, stdout, stderr, stream):
        # отдаём вывод кусками, как настоящий Docker
        return iter([self.logs_bytes[i:i + 1000] for i in range(0, len(self.logs_bytes), 1000)])

    def remove(self, force):
        self.removed = True


class FakeContainers:
    def __init__(self, make_container):
        self.make_container = make_container
        self.created = []   # (image, kwargs) каждого create
        self.lock = threading.Lock()

    def create(self, image, **kwargs):
        with self.lock:
            self.created.append((image, kwargs))
        return self.make_container(kwargs)


class FakeDocker:
    def __init__(self, make_container):
        self.containers = FakeContainers(make_container)


def echo_container(kwargs):
    """Контейнер, который "печатает" каждый вход как вывод"""
    inputs = json.loads(kwargs["environment"]["TEST_INPUTS"])
    results = [{"status": "ok", "stdout": text, "stderr": ""} for text in inputs]
    return FakeContainer(json.dumps(results).encode())


def request(code="print(1)", inputs=("1",), token=TOKEN, **extra):
    req = {"token": token, "code": code, "inputs": list(inputs)}
    req.update(extra)
    return req


def test_bad_token_forbidden():
    runner = Runner(FakeDocker(echo_container), TOKEN)
    response = runner.handle(request(token="wrong"))
    assert response["status"] == "error"
    assert response["code"] == "FORBIDDEN"


def test_good_request_ok():
    runner = Runner(FakeDocker(echo_container), TOKEN)
    response = runner.handle(request(inputs=["a", "b"]))
    assert response["status"] == "ok"
    assert [r["stdout"] for r in response["data"]["results"]] == ["a", "b"]


@pytest.mark.parametrize("bad", [
    request(code=123),
    request(code="x" * (10 * 1024 + 1)),
    request(inputs=["1"] * 21),
    request(inputs=["x" * (4 * 1024 + 1)]),
    request(inputs=[5]),
    {"token": TOKEN, "code": "x", "inputs": "1"},
    request(options={"privileged": True}),
])
def test_validate_rejects(bad):
    with pytest.raises(ValueError):
        validate_request(bad, TOKEN)
    # и через handle это обычная ошибка, а не падение
    runner = Runner(FakeDocker(echo_container), TOKEN)
    assert runner.handle(bad)["code"] == "BAD_REQUEST"


def test_sandbox_options_fixed():
    docker = FakeDocker(echo_container)
    runner = Runner(docker, TOKEN)
    runner.handle(request(privileged=True, volumes={"/": "/host"}))
    # лишние поля отклонены, контейнер даже не создан
    assert docker.containers.created == []

    runner.handle(request(code="print(2)", inputs=["7"]))
    image, kwargs = docker.containers.created[0]
    assert image == SANDBOX_IMAGE
    environment = kwargs.pop("environment")
    # ровно наши параметры песочницы, и ничего из запроса
    assert kwargs == SANDBOX_OPTIONS
    assert environment == {"SOLUTION_CODE": "print(2)", "TEST_INPUTS": json.dumps(["7"])}

    assert SANDBOX_OPTIONS["network_mode"] == "none"
    assert SANDBOX_OPTIONS["user"] == "nobody"
    assert SANDBOX_OPTIONS["cap_drop"] == ["ALL"]
    assert "privileged" not in SANDBOX_OPTIONS
    assert "volumes" not in SANDBOX_OPTIONS


def crashed(count):
    return [{"status": "crashed", "stdout": "", "stderr": ""}] * count


def test_bad_json_is_crashed():
    runner = Runner(FakeDocker(lambda kw: FakeContainer(b"not json")), TOKEN)
    assert runner.run("x", ["1", "2"]) == crashed(2)


def test_wrong_length_is_crashed():
    one_result = json.dumps([{"status": "ok", "stdout": "", "stderr": ""}]).encode()
    runner = Runner(FakeDocker(lambda kw: FakeContainer(one_result)), TOKEN)
    assert runner.run("x", ["1", "2"]) == crashed(2)


def test_unknown_status_is_crashed():
    fake = json.dumps([{"status": "passed", "stdout": "", "stderr": ""}]).encode()
    runner = Runner(FakeDocker(lambda kw: FakeContainer(fake)), TOKEN)
    assert runner.run("x", ["1"]) == crashed(1)


def test_too_much_logs_is_crashed():
    flood = b"x" * (runner_module.LOGS_MAX + 10)
    runner = Runner(FakeDocker(lambda kw: FakeContainer(flood)), TOKEN)
    assert runner.run("x", ["1"]) == crashed(1)


def test_container_removed_on_error():
    containers = []

    def make(kwargs):
        container = FakeContainer(wait_error=TimeoutError("too slow"))
        containers.append(container)
        return container

    runner = Runner(FakeDocker(make), TOKEN)
    assert runner.run("x", ["1"]) == crashed(1)
    assert containers[0].removed is True


def test_empty_inputs_no_container():
    docker = FakeDocker(echo_container)
    assert Runner(docker, TOKEN).run("x", []) == []
    assert docker.containers.created == []


def test_parallel_limit():
    release = threading.Event()
    docker = FakeDocker(lambda kw: FakeContainer(
        json.dumps([{"status": "ok", "stdout": "", "stderr": ""}]).encode(), release=release))
    runner = Runner(docker, TOKEN)

    threads = [threading.Thread(target=runner.run, args=("x", ["1"])) for _ in range(MAX_PARALLEL + 1)]
    for t in threads:
        t.start()
    time.sleep(0.3)
    # заняты все места: четвёртый контейнер ещё не создан
    assert len(docker.containers.created) == MAX_PARALLEL

    release.set()
    for t in threads:
        t.join(5)
    assert len(docker.containers.created) == MAX_PARALLEL + 1
