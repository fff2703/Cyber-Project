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


def test_real_hidden_inputs_do_not_leak(docker_runner, tmp_path):
    """
    Код ученика читает окружение главного процесса контейнера (/proc/1/environ):
    там лежит TEST_INPUTS. Скрытые входы идут в другом контейнере,
    поэтому в выводе видимого теста их нет
    """
    from server.auth import AuthManager
    from server.client_handler import ClientHandler
    from server.database import Database
    from server.sessions import SessionManager

    db = Database(str(tmp_path / "test.db"))
    db.init_schema()
    auth = AuthManager(db, pepper="test-pepper")
    teacher = auth.create_teacher("teacher", "teacherpass1")
    lesson_id = db.create_lesson("L", "t", "c", 1, teacher)
    tests = [
        {"input": "visible-in", "expected_output": "x", "is_hidden": False},
        {"input": "SECRET-HIDDEN-IN", "expected_output": "x", "is_hidden": True},
    ]
    task_id = db.save_task(None, lesson_id, "Leak", "s", "", 1, tests)
    auth.register("dana", "danapass123")

    # Runner.run и RunnerClient.run принимают одно и то же, поэтому сервер работает с настоящим Docker
    handler = ClientHandler(None, ("127.0.0.1", 1), db, auth, SessionManager(), runner=docker_runner)
    login = {"username": "dana", "password": "danapass123"}
    token = handler.dispatch({"cmd": "login", "data": login})["data"]["token"]
    code = 'data = open("/proc/1/environ", "rb").read().decode(errors="replace")\ninput()\nprint(data)\n'
    request = {"cmd": "submit_code", "token": token, "data": {"task_id": task_id, "code": code}}
    response = handler.dispatch(request)
    assert response["status"] == "ok", response

    visible = db.get_submission(response["data"]["submission_id"])["results"][0]
    # путь утечки настоящий: свой вход код видит
    assert "visible-in" in visible["stdout"]
    # а скрытый вход до него не дошёл
    assert "SECRET-HIDDEN-IN" not in visible["stdout"]
