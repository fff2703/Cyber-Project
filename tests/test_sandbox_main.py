"""
Тесты кода, который работает внутри песочницы
Docker тут не нужен: функции вызываются напрямую, а код ученика
запускается обычным python в отдельном процессе
"""

import json

import pytest

from sandbox import sandbox_main
from sandbox.sandbox_main import OUTPUT_MAX, run_all


@pytest.fixture(autouse=True)
def short_timeout(monkeypatch):
    # чтобы тест с бесконечным циклом ждал 1 секунду, а не 2
    monkeypatch.setattr(sandbox_main, "TEST_TIMEOUT", 1)


def run(tmp_path, code, stdin_text=""):
    """Один запуск с одним входом, возвращает результат этого теста"""
    results = run_all(code, [stdin_text], workdir=str(tmp_path))
    assert len(results) == 1
    return results[0]


def test_ok_with_input(tmp_path):
    result = run(tmp_path, "print(int(input()) * 2)", "21")
    assert result == {"status": "ok", "stdout": "42\n", "stderr": ""}


def test_each_input_separately(tmp_path):
    results = run_all("print(input())", ["a", "b", "c"], workdir=str(tmp_path))
    assert [r["stdout"] for r in results] == ["a\n", "b\n", "c\n"]


def test_error_has_traceback(tmp_path):
    result = run(tmp_path, "print(1 / 0)")
    assert result["status"] == "error"
    assert "ZeroDivisionError" in result["stderr"]


def test_timeout(tmp_path):
    result = run(tmp_path, "while True:\n    pass")
    assert result["status"] == "timeout"


def test_output_trimmed(tmp_path):
    result = run(tmp_path, "print('x' * 100000)")
    assert result["status"] == "ok"
    assert len(result["stdout"]) <= OUTPUT_MAX


def test_non_utf8_output(tmp_path):
    # байт 0xFF не бывает в UTF-8: песочница не должна на нём упасть
    result = run(tmp_path, "import sys\nsys.stdout.buffer.write(b'ok\\xff')")
    assert result["status"] == "ok"
    assert result["stdout"].startswith("ok")


def test_extra_input_is_eof(tmp_path):
    # строка входа одна, а input() два: второй получает EOFError, а не ждёт вечно
    result = run(tmp_path, "a = input()\nb = input()", "1")
    assert result["status"] == "error"
    assert "EOFError" in result["stderr"]


def test_child_env_is_clean(tmp_path, monkeypatch):
    monkeypatch.setenv("SOLUTION_CODE", "secret")
    monkeypatch.setenv("TEST_INPUTS", "secret")
    result = run(tmp_path, "import os\nprint(sorted(os.environ))")
    assert "SOLUTION_CODE" not in result["stdout"]
    assert "TEST_INPUTS" not in result["stdout"]


def test_main_prints_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SOLUTION_CODE", "print(input()[::-1])")
    monkeypatch.setenv("TEST_INPUTS", json.dumps(["abc", "xy"]))
    monkeypatch.setattr(sandbox_main, "WORKDIR", str(tmp_path))

    sandbox_main.main()

    results = json.loads(capsys.readouterr().out)
    assert [r["stdout"] for r in results] == ["cba\n", "yx\n"]
