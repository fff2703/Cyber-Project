import sqlite3

import pytest

from server.database import Database


@pytest.fixture
def db(tmp_path):
    # tmp_path это временная папка pytest, после теста она удаляется
    database = Database(str(tmp_path / "test.db"))
    database.init_schema()
    return database


@pytest.fixture
def teacher_id(db):
    return db.create_user("teacher", b"hash", b"salt", "teacher")


def test_user_crud(db):
    user_id = db.create_user("sasha", b"hash123", b"salt123", "student")
    user = db.get_user_by_username("sasha")

    assert user["id"] == user_id
    assert user["role"] == "student"
    assert user["pw_hash"] == b"hash123"
    assert user["failed_attempts"] == 0
    assert user["locked_until"] is None

    db.update_login_state(user_id, 3, "2026-12-15T10:00:00")
    user = db.get_user_by_username("sasha")
    assert user["failed_attempts"] == 3
    assert user["locked_until"] == "2026-12-15T10:00:00"

    assert db.get_user_by_username("nobody") is None


def test_duplicate_username_raises(db):
    db.create_user("sasha", b"h", b"s", "student")
    with pytest.raises(sqlite3.IntegrityError):
        db.create_user("sasha", b"h2", b"s2", "student")


def test_wrong_role_raises(db):
    # CHECK в схеме не даёт записать неизвестную роль
    with pytest.raises(sqlite3.IntegrityError):
        db.create_user("hacker", b"h", b"s", "admin")


def test_log_login(db):
    db.log_login("sasha", "127.0.0.1", False)
    db.log_login("sasha", "127.0.0.1", True)
    log = db.list_login_log()
    assert len(log) == 2
    assert log[0]["success"] == 0
    assert log[1]["success"] == 1


def test_lesson_crud(db, teacher_id):
    lesson_id = db.create_lesson("SQL Injection", "sqli", "text", 1, teacher_id)

    lesson = db.get_lesson(lesson_id)
    assert lesson["title"] == "SQL Injection"

    assert db.update_lesson(lesson_id, "SQLi basics", "sqli", "new text", 2) is True
    lesson = db.get_lesson(lesson_id)
    assert lesson["title"] == "SQLi basics"
    assert lesson["content"] == "new text"

    assert len(db.list_lessons()) == 1

    assert db.delete_lesson(lesson_id) is True
    assert db.get_lesson(lesson_id) is None

    # урока больше нет: изменить и удалить нечего
    assert db.update_lesson(lesson_id, "x", "x", "x", 1) is False
    assert db.delete_lesson(lesson_id) is False


def test_lessons_sorted_by_order(db, teacher_id):
    db.create_lesson("Second", "t", "c", 2, teacher_id)
    db.create_lesson("First", "t", "c", 1, teacher_id)
    titles = [lesson["title"] for lesson in db.list_lessons()]
    assert titles == ["First", "Second"]


def test_lesson_video_url(db, teacher_id):
    with_video = db.create_lesson("Loops", "loops", "text", 1, teacher_id, video_url="https://x")
    without = db.create_lesson("Lists", "lists", "text", 2, teacher_id)
    assert db.get_lesson(with_video)["video_url"] == "https://x"
    # без аргумента ссылка пустая строка, а не None
    assert db.get_lesson(without)["video_url"] == ""
    assert db.list_lessons()[0]["video_url"] == "https://x"

    db.update_lesson(without, "Lists", "lists", "text", 2, video_url="https://y")
    assert db.get_lesson(without)["video_url"] == "https://y"


def make_task(db, lesson_id, tests=None, task_id=None):
    """Создаёт (или меняет) задачу с тестами, возвращает её id"""
    if tests is None:
        tests = [
            {"input": "2", "expected_output": "4", "is_hidden": False},
            {"input": "5", "expected_output": "10", "is_hidden": True},
        ]
    return db.save_task(task_id, lesson_id, "Double", "Print n*2", "n = int(input())", 1, tests)


@pytest.fixture
def lesson_id(db, teacher_id):
    return db.create_lesson("Loops", "loops", "text", 1, teacher_id)


def test_save_task_creates_and_replaces_tests(db, lesson_id):
    task_id = make_task(db, lesson_id)

    task = db.get_task(task_id)
    assert task["title"] == "Double"
    assert task["starter_code"] == "n = int(input())"
    assert [t["id"] for t in db.list_tasks(lesson_id)] == [task_id]

    tests = db.get_tests(task_id)
    assert len(tests) == 2
    assert tests[0]["input"] == "2"
    # в базе 0/1, наружу отдаём настоящий bool
    assert tests[0]["is_hidden"] is False
    assert tests[1]["is_hidden"] is True

    # повторное сохранение с тем же id заменяет все старые тесты
    same_id = make_task(db, lesson_id, [{"input": "1", "expected_output": "2", "is_hidden": False}], task_id)
    assert same_id == task_id
    tests = db.get_tests(task_id)
    assert len(tests) == 1
    assert tests[0]["expected_output"] == "2"


def test_delete_task(db, lesson_id):
    task_id = make_task(db, lesson_id)
    assert db.delete_task(task_id) is True
    assert db.get_task(task_id) is None
    assert db.get_tests(task_id) == []
    assert db.delete_task(task_id) is False


def test_delete_lesson_cascades_tasks_tests_submissions(db, lesson_id):
    student_id = db.create_user("sasha", b"h", b"s", "student")
    task_id = make_task(db, lesson_id)
    sub_id = db.save_submission(student_id, task_id, "print(4)", "hash", 1, 2, [])

    db.delete_lesson(lesson_id)
    # всё, что связано с уроком, удалилось вместе с ним (ON DELETE CASCADE)
    assert db.get_task(task_id) is None
    assert db.get_tests(task_id) == []
    assert db.get_submission(sub_id) is None


def test_submission_roundtrip(db, lesson_id):
    student_id = db.create_user("sasha", b"h", b"s", "student")
    task_id = make_task(db, lesson_id)
    results = [{"n": 1, "passed": True}, {"n": 2, "passed": False}]
    sub_id = db.save_submission(student_id, task_id, "print(4)", "abc", 1, 2, results)

    sub = db.get_submission(sub_id)
    assert sub["username"] == "sasha"
    assert sub["task_title"] == "Double"
    assert sub["lesson_id"] == lesson_id
    assert sub["code"] == "print(4)"
    assert (sub["passed"], sub["total"]) == (1, 2)
    # results хранится как JSON-текст, а возвращается списком
    assert sub["results"] == results
    assert sub["ai_feedback"] is None
    assert sub["teacher_comment"] is None

    feedback = {"works": "a", "problem": "b", "hint": "c", "style": "d"}
    assert db.set_ai_feedback(sub_id, feedback) is True
    assert db.set_teacher_comment(sub_id, "Good job") is True
    sub = db.get_submission(sub_id)
    assert sub["ai_feedback"] == feedback
    assert sub["teacher_comment"] == "Good job"

    assert db.get_submission(9999) is None


def test_find_feedback_by_hash(db, lesson_id):
    student_id = db.create_user("sasha", b"h", b"s", "student")
    task_id = make_task(db, lesson_id)
    other_task = make_task(db, lesson_id)
    feedback = {"works": "a", "problem": "", "hint": "c", "style": "d"}

    # сдача без отзыва не считается
    db.save_submission(student_id, task_id, "x", "same", 0, 2, [])
    assert db.find_feedback(task_id, "same") is None

    sub_id = db.save_submission(student_id, task_id, "x", "same", 0, 2, [])
    db.set_ai_feedback(sub_id, feedback)
    assert db.find_feedback(task_id, "same") == feedback
    # другой хеш или другая задача: отзыва нет
    assert db.find_feedback(task_id, "other") is None
    assert db.find_feedback(other_task, "same") is None


def test_best_results(db, lesson_id):
    sasha = db.create_user("sasha", b"h", b"s", "student")
    dana = db.create_user("dana", b"h", b"s", "student")
    task_id = make_task(db, lesson_id)

    db.save_submission(sasha, task_id, "a", "h1", 1, 3, [])
    last = db.save_submission(sasha, task_id, "b", "h2", 3, 3, [])
    db.save_submission(dana, task_id, "c", "h3", 2, 3, [])

    mine = db.list_best_results(sasha)
    assert len(mine) == 1
    row = mine[0]
    assert row["username"] == "sasha"
    assert row["task_title"] == "Double"
    assert row["lesson_id"] == lesson_id
    assert row["lesson_title"] == db.get_lesson(lesson_id)["title"]
    assert (row["best_passed"], row["total"], row["attempts"]) == (3, 3, 2)
    assert row["last_submission_id"] == last

    # без user_id: все ученики
    assert {r["username"] for r in db.list_best_results()} == {"sasha", "dana"}


def test_set_feedback_on_deleted_submission(db, lesson_id):
    student_id = db.create_user("sasha", b"h", b"s", "student")
    task_id = make_task(db, lesson_id)
    sub_id = db.save_submission(student_id, task_id, "x", "h", 0, 2, [])
    db.delete_task(task_id)
    # фоновый AI-поток может прийти после удаления: просто False, без исключения
    assert db.set_ai_feedback(sub_id, {"works": "", "problem": "", "hint": "", "style": ""}) is False


def test_injection_string_stored_literally(db, teacher_id):
    evil = "'); DROP TABLE users; --"
    lesson_id = db.create_lesson(evil, "t", "c", 1, teacher_id)

    # таблица users на месте, а строка сохранилась как обычный текст
    assert db.get_user_by_username("teacher") is not None
    assert db.get_lesson(lesson_id)["title"] == evil


def test_list_lessons_counts_tasks(db):
    teacher_id = db.create_user("t1", "h", "s", "teacher")
    lesson_id = db.create_lesson("L", "t", "c", 1, teacher_id)
    db.create_lesson("Empty", "t", "c", 2, teacher_id)
    tests = [{"input": "", "expected_output": "1", "is_hidden": False}]
    db.save_task(None, lesson_id, "A", "s", "", 1, tests)
    db.save_task(None, lesson_id, "B", "s", "", 2, tests)
    counts = [lesson["task_count"] for lesson in db.list_lessons()]
    assert counts == [2, 0]
