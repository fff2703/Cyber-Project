"""Тесты проверки вывода: сравнение, подсчёт баллов, что видит ученик"""

from server.checker import (
    SHOW_MAX,
    ActiveChecks,
    count_passed,
    for_student,
    for_teacher,
    grade,
    normalize,
)


def make_tests():
    # тот же формат, что возвращает Database.get_tests
    return [
        {"id": 1, "input": "2", "expected_output": "4", "is_hidden": False},
        {"id": 2, "input": "5", "expected_output": "10", "is_hidden": True},
    ]


def out(stdout, status="ok", stderr=""):
    # так отвечает runner на один тест
    return {"status": status, "stdout": stdout, "stderr": stderr}


def test_normalize_trailing_spaces_and_lines():
    assert normalize("5 \n\n") == normalize("5")
    assert normalize("a  \nb\t\n") == "a\nb"
    # перенос строки Windows считается обычным
    assert normalize("a\r\nb") == normalize("a\nb")


def test_normalize_keeps_inner_difference():
    # пробел в середине строки важен
    assert normalize("1 2") != normalize("12")
    # пробел в начале строки тоже
    assert normalize(" 5") != normalize("5")


def test_grade_pass_fail_and_error_status():
    results = grade(make_tests(), [out("4\n"), out("11\n")])
    assert results[0] == {
        "n": 1, "hidden": False, "input": "2", "expected": "4",
        "stdout": "4\n", "stderr": "", "status": "ok", "passed": True,
    }
    assert results[1]["n"] == 2
    assert results[1]["hidden"] is True
    assert results[1]["passed"] is False
    assert count_passed(results) == 1

    # вывод правильный, но программа потом упала: тест не засчитан
    results = grade(make_tests(), [out("4\n", "error", "Traceback ..."), out("10")])
    assert results[0]["passed"] is False
    assert count_passed(results) == 1


def test_grade_crashed_and_timeout_not_passed():
    results = grade(make_tests(), [out("", "crashed"), out("10", "timeout")])
    assert count_passed(results) == 0


def test_for_student_hides_hidden():
    results = grade(make_tests(), [out("4"), out("10", stderr="secret")])
    shown = for_student(results)

    # у видимого теста ученик видит всё
    assert shown[0]["input"] == "2"
    assert shown[0]["expected"] == "4"
    assert shown[0]["stdout"] == "4"

    # у скрытого только номер и статус
    assert shown[1] == {"n": 2, "hidden": True, "status": "ok", "passed": True}

    # исходный список не испорчен: учитель видит всё
    assert results[1]["input"] == "5"
    assert for_teacher(results)[1]["stderr"] == "secret"


def test_show_max_trims():
    long_text = "x" * (SHOW_MAX + 500)
    results = grade(make_tests(), [out(long_text, stderr=long_text), out(long_text)])

    assert len(for_student(results)[0]["stdout"]) <= SHOW_MAX
    assert len(for_student(results)[0]["stderr"]) <= SHOW_MAX
    assert len(for_teacher(results)[1]["stdout"]) <= SHOW_MAX
    # обрезается только то, что уходит клиенту, в результатах вывод полный
    assert len(results[0]["stdout"]) == SHOW_MAX + 500


def test_active_checks():
    checks = ActiveChecks()
    assert checks.try_start(7) is True
    # пока проверка идёт, второй раз нельзя
    assert checks.try_start(7) is False
    # другому ученику можно
    assert checks.try_start(8) is True

    checks.finish(7)
    assert checks.try_start(7) is True

    # finish для того, кого нет, не падает
    checks.finish(999)
