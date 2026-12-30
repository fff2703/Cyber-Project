"""
Программа, которая работает ВНУТРИ песочницы (Docker-контейнера)

Runner запускает контейнер и передаёт через переменные окружения:
    SOLUTION_CODE - код ученика
    TEST_INPUTS   - входы тестов, JSON-список строк

Для каждого входа код ученика запускается отдельным процессом,
результаты печатаются одной строкой JSON. Runner читает эту строку

Правильных ответов здесь нет: сравнивает их сервер. Поэтому, даже если код
ученика как-то испортит наш вывод, получить балл без решения он не сможет

Сама изоляция (нет сети, лимиты памяти и процессов, пользователь nobody)
делается не здесь, а параметрами контейнера в runner
"""

import json
import os
import subprocess  # nosec B404 - запускаем код ученика, но только внутри изолированного контейнера
import sys

TEST_TIMEOUT = 2          # секунд на один тест
OUTPUT_MAX = 16 * 1024    # сколько символов вывода сохраняем на один поток
# bandit B108: /tmp внутри контейнера песочницы, это отдельный tmpfs только для одной проверки
WORKDIR = "/tmp"  # nosec B108

# окружение для кода ученика: только самое нужное
# SOLUTION_CODE и TEST_INPUTS сюда специально не попадают
CHILD_ENV = {"PATH": "/usr/local/bin:/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"}


def read_limited(path):
    """Читает из файла не больше OUTPUT_MAX символов"""
    # errors="replace": байт не из UTF-8 превращается в знак замены, а не роняет программу
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read(OUTPUT_MAX)


def run_one(code_path, stdin_text, timeout, workdir):
    """
    Запускает код ученика один раз с одним входом
    Возвращает {"status": "ok" | "error" | "timeout", "stdout", "stderr"}
    """
    out_path = os.path.join(workdir, "stdout.txt")
    err_path = os.path.join(workdir, "stderr.txt")

    # вывод пишем в файлы, а не в память: если код напечатает гигабайт,
    # запись упрётся в размер /tmp (16 МБ), а наша память не закончится
    with open(out_path, "w") as out, open(err_path, "w") as err:
        try:
            process = subprocess.run(  # nosec B603 - команда фиксирована, код ученика это только файл
                [sys.executable, code_path],
                input=stdin_text,
                stdout=out,
                stderr=err,
                timeout=timeout,
                env=CHILD_ENV,
                text=True,
            )
            status = "ok" if process.returncode == 0 else "error"
        except subprocess.TimeoutExpired:
            # subprocess.run сам убивает процесс, когда время вышло
            status = "timeout"

    return {"status": status, "stdout": read_limited(out_path), "stderr": read_limited(err_path)}


def run_all(code, inputs, workdir=WORKDIR):
    """Сохраняет код в файл и прогоняет его на каждом входе по очереди"""
    code_path = os.path.join(workdir, "solution.py")
    with open(code_path, "w", encoding="utf-8") as f:
        f.write(code)

    # TEST_TIMEOUT читаем здесь, а не в параметре по умолчанию:
    # так его можно поменять в тестах
    return [run_one(code_path, stdin_text, TEST_TIMEOUT, workdir) for stdin_text in inputs]


def main():
    code = os.environ["SOLUTION_CODE"]
    inputs = json.loads(os.environ["TEST_INPUTS"])
    results = run_all(code, inputs, WORKDIR)
    print(json.dumps(results))


if __name__ == "__main__":
    main()
