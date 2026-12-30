"""
Тесты с настоящим Docker: вредный код в настоящей песочнице
Пропускаются, если Docker недоступен или образ codecell-sandbox не собран
Собрать образ: docker build -t codecell-sandbox sandbox
"""

import time

import pytest

pytestmark = pytest.mark.docker


def run_one(docker_runner, code, stdin_text=""):
    return docker_runner.run(code, [stdin_text])[0]


def assert_still_works(docker_runner):
    # после вредного кода runner и Docker работают как обычно
    assert run_one(docker_runner, "print(input())", "ok") == {"status": "ok", "stdout": "ok\n", "stderr": ""}


def test_real_correct(docker_runner):
    results = docker_runner.run("print(int(input()) * 2)", ["2", "5"])
    assert [r["stdout"] for r in results] == ["4\n", "10\n"]


def test_real_infinite_loop(docker_runner):
    start = time.time()
    result = run_one(docker_runner, "while True:\n    pass")
    assert result["status"] in ("timeout", "crashed")
    assert time.time() - start <= 17
    assert_still_works(docker_runner)


def test_real_fork_bomb(docker_runner):
    result = run_one(docker_runner, "import os\nwhile True:\n    os.fork()")
    assert result["status"] != "ok"
    assert_still_works(docker_runner)


def test_real_write_etc(docker_runner):
    result = run_one(docker_runner, "open('/etc/passwd', 'w').write('x')")
    assert result["status"] == "error"
    assert "Error" in result["stderr"]


def test_real_no_network(docker_runner):
    code = "import socket\nsocket.create_connection(('1.1.1.1', 53), 2)"
    result = run_one(docker_runner, code)
    assert result["status"] == "error"


def test_real_memory(docker_runner):
    result = run_one(docker_runner, "x = bytearray(10 ** 9)\nprint(len(x))")
    assert result["status"] != "ok"
    assert_still_works(docker_runner)


def test_real_not_root(docker_runner):
    result = run_one(docker_runner, "import os\nprint(os.getuid())")
    assert result["stdout"] != "0\n"


def test_real_flood_proc_stdout(docker_runner):
    # пишем 10 МБ прямо в вывод контейнера, мимо sandbox_main
    code = "f = open('/proc/1/fd/1', 'w')\nfor i in range(10000):\n    f.write('x' * 1000)\nf.close()"
    result = run_one(docker_runner, code)
    assert result["status"] in ("crashed", "error")
    assert_still_works(docker_runner)
