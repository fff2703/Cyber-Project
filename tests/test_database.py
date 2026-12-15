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


def test_question_crud(db, teacher_id):
    lesson_id = db.create_lesson("XSS", "xss", "text", 1, teacher_id)
    q_id = db.create_question(lesson_id, "choice", "What is XSS?", ["A", "B", "C"], "B")

    questions = db.get_questions(lesson_id, include_answers=True)
    assert len(questions) == 1
    assert questions[0]["options"] == ["A", "B", "C"]
    assert questions[0]["correct_answer"] == "B"

    assert db.update_question(q_id, "What is XSS now?", ["A", "B"], "A") is True
    q = db.get_questions(lesson_id, include_answers=True)[0]
    assert q["text"] == "What is XSS now?"
    assert q["options"] == ["A", "B"]
    assert q["correct_answer"] == "A"

    assert db.delete_question(q_id) is True
    assert db.get_questions(lesson_id, include_answers=True) == []


def test_open_question_has_no_options(db, teacher_id):
    lesson_id = db.create_lesson("XSS", "xss", "text", 1, teacher_id)
    db.create_question(lesson_id, "open", "Explain XSS", None, "script in page")
    q = db.get_questions(lesson_id, include_answers=True)[0]
    assert q["options"] is None


def test_questions_hide_answers(db, teacher_id):
    lesson_id = db.create_lesson("XSS", "xss", "text", 1, teacher_id)
    db.create_question(lesson_id, "choice", "Q?", ["A", "B"], "A")
    q = db.get_questions(lesson_id, include_answers=False)[0]
    assert "correct_answer" not in q


def test_delete_lesson_cascades_questions(db, teacher_id):
    lesson_id = db.create_lesson("XSS", "xss", "text", 1, teacher_id)
    db.create_question(lesson_id, "choice", "Q?", ["A", "B"], "A")
    db.delete_lesson(lesson_id)
    # вопросы удалились вместе с уроком (ON DELETE CASCADE)
    assert db.get_questions(lesson_id, include_answers=True) == []


def test_attempts(db, teacher_id):
    student_id = db.create_user("sasha", b"h", b"s", "student")
    lesson_id = db.create_lesson("XSS", "xss", "text", 1, teacher_id)
    q_id = db.create_question(lesson_id, "open", "Explain", None, "ref")

    attempt_id = db.save_attempt(student_id, lesson_id, 2, 3)
    db.save_open_answer(attempt_id, q_id, "my answer")

    mine = db.list_attempts(student_id)
    assert len(mine) == 1
    assert mine[0]["score"] == 2
    assert mine[0]["total"] == 3
    assert mine[0]["username"] == "sasha"
    assert mine[0]["lesson_title"] == "XSS"

    # без user_id возвращаются попытки всех учеников
    assert len(db.list_attempts()) == 1


def test_injection_string_stored_literally(db, teacher_id):
    evil = "'); DROP TABLE users; --"
    lesson_id = db.create_lesson(evil, "t", "c", 1, teacher_id)

    # таблица users на месте, а строка сохранилась как обычный текст
    assert db.get_user_by_username("teacher") is not None
    assert db.get_lesson(lesson_id)["title"] == evil
