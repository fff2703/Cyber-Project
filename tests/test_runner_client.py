"""Тесты RunnerClient: настоящий Runner с фейковым Docker на 127.0.0.1"""

import socket
import threading

import pytest

from runner.runner import Runner, serve
from server.runner_client import RunnerClient, RunnerDown
from tests.test_runner import FakeDocker, echo_container

TOKEN = "test-token"


@pytest.fixture
def runner_port():
    # порт 0: система сама выберет свободный порт
    server_sock = socket.create_server(("127.0.0.1", 0))
    port = server_sock.getsockname()[1]
    runner = Runner(FakeDocker(echo_container), TOKEN)
    threading.Thread(target=serve, args=(runner, server_sock), daemon=True).start()
    yield port
    server_sock.close()


def free_port():
    # порт, на котором точно никто не слушает
    with socket.create_server(("127.0.0.1", 0)) as s:
        return s.getsockname()[1]


def test_run_returns_results(runner_port):
    client = RunnerClient("127.0.0.1", runner_port, TOKEN)
    results = client.run("print(input())", ["a", "b"])
    assert results == [
        {"status": "ok", "stdout": "a", "stderr": ""},
        {"status": "ok", "stdout": "b", "stderr": ""},
    ]


def test_big_request_and_response(runner_port):
    # 20 входов по 4 КБ: больше лимита клиентского протокола 64 КБ
    client = RunnerClient("127.0.0.1", runner_port, TOKEN)
    inputs = ["x" * 4096] * 20
    results = client.run("x" * 10240, inputs)
    assert len(results) == 20


def test_runner_not_running_raises():
    client = RunnerClient("127.0.0.1", free_port(), TOKEN, timeout=2)
    with pytest.raises(RunnerDown):
        client.run("x", ["1"])


def test_error_response_raises(runner_port):
    client = RunnerClient("127.0.0.1", runner_port, "wrong-token")
    with pytest.raises(RunnerDown):
        client.run("x", ["1"])


def test_empty_inputs_no_network():
    # порт никто не слушает, но запроса и не будет
    client = RunnerClient("127.0.0.1", free_port(), TOKEN)
    assert client.run("x", []) == []
