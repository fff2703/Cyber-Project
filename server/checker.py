"""
Проверка решения ученика

Runner возвращает только то, что напечатал код. Сравнивает с правильным
ответом сервер, здесь. Поэтому ожидаемые ответы никогда не попадают в
контейнер, и подделать балл изнутри песочницы нельзя

Здесь же решается, что из результатов увидит ученик, а что только учитель
"""

import threading

# сколько символов вывода отправляем клиенту, полный вывод хранится в базе
SHOW_MAX = 2000

# текстовые поля, которые обрезаются до SHOW_MAX
TEXT_FIELDS = ("input", "expected", "stdout", "stderr")


def normalize(text):
    """
    Приводит вывод к одному виду перед сравнением:
    \\r\\n -> \\n, пробелы в конце каждой строки и пустые строки в конце убираются
    Так "5 \\n\\n" и "5" считаются одним ответом, а "1 2" и "12" нет
    """
    lines = text.replace("\r\n", "\n").split("\n")
    lines = [line.rstrip() for line in lines]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def grade(tests, outputs):
    """
    tests   - тесты из базы (Database.get_tests)
    outputs - ответы runner {"status", "stdout", "stderr"} в том же порядке
    Возвращает список результатов, по одному на тест
    """
    results = []
    for n, (test, output) in enumerate(zip(tests, outputs), start=1):
        # тест засчитан, только если программа завершилась без ошибки
        # И напечатала правильный ответ
        passed = output["status"] == "ok" and normalize(output["stdout"]) == normalize(test["expected_output"])
        results.append({
            "n": n,
            "hidden": test["is_hidden"],
            "input": test["input"],
            "expected": test["expected_output"],
            "stdout": output["stdout"],
            "stderr": output["stderr"],
            "status": output["status"],
            "passed": passed,
        })
    return results


def count_passed(results):
    return sum(1 for result in results if result["passed"])


def _trim(result):
    """Копия результата, где длинные тексты обрезаны до SHOW_MAX"""
    trimmed = dict(result)
    for field in TEXT_FIELDS:
        if field in trimmed:
            trimmed[field] = trimmed[field][:SHOW_MAX]
    return trimmed


def for_student(results):
    """
    Что можно показать ученику: у скрытых тестов только номер и статус,
    иначе он увидит вход и правильный ответ и подгонит под них код
    """
    shown = []
    for result in results:
        if result["hidden"]:
            shown.append({
                "n": result["n"],
                "hidden": True,
                "status": result["status"],
                "passed": result["passed"],
            })
        else:
            shown.append(_trim(result))
    return shown


def for_teacher(results):
    """Учитель видит всё, только длинный вывод обрезан"""
    return [_trim(result) for result in results]


class ActiveChecks:
    """
    Кто из учеников сейчас ждёт проверку
    Один ученик не может запустить вторую проверку, пока не закончилась первая,
    иначе он один может занять всю очередь runner
    Общий объект на весь сервер, поэтому нужен замок
    """

    def __init__(self):
        self.user_ids = set()
        self.lock = threading.Lock()

    def try_start(self, user_id):
        """True: проверку можно начинать. False: у ученика уже идёт проверка"""
        with self.lock:
            if user_id in self.user_ids:
                return False
            self.user_ids.add(user_id)
            return True

    def finish(self, user_id):
        with self.lock:
            # discard не падает, если такого id нет
            self.user_ids.discard(user_id)
