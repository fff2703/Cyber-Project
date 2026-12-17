"""Тесты команд: dispatch вызывается напрямую, без сети"""

import pytest

from server.auth import AuthManager
from server.client_handler import ClientHandler
from server.database import Database
from server.sessions import SessionManager

ADDR = ("127.0.0.1", 50000)


@pytest.fixture
def env(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    db.init_schema()
    auth = AuthManager(db, pepper="test-pepper")
    sessions = SessionManager()
    auth.create_teacher("teacher", "teacherpass1")
    handler = ClientHandler(None, ADDR, db, auth, sessions)
    return handler, db


def call(handler, cmd, data=None, token=None):
    return handler.dispatch({"cmd": cmd, "token": token, "data": data or {}})


def login(handler, username, password):
    response = call(handler, "login", {"username": username, "password": password})
    assert response["status"] == "ok", response
    return response["data"]["token"]


@pytest.fixture
def teacher(env):
    handler, _ = env
    return login(handler, "teacher", "teacherpass1")


@pytest.fixture
def student(env):
    handler, _ = env
    call(handler, "register", {"username": "sasha", "password": "password123"})
    return login(handler, "sasha", "password123")


@pytest.fixture
def lesson_id(env, teacher):
    """Урок с двумя вопросами choice и одним open"""
    handler, _ = env
    r = call(handler, "create_lesson", {
        "title": "XSS", "topic": "xss", "content": "text", "order_num": 1
    }, teacher)
    lid = r["data"]["id"]
    call(handler, "create_question", {
        "lesson_id": lid, "kind": "choice", "text": "Q1",
        "options": ["A", "B"], "correct_answer": "A",
    }, teacher)
    call(handler, "create_question", {
        "lesson_id": lid, "kind": "choice", "text": "Q2",
        "options": ["C", "D", "E"], "correct_answer": "E",
    }, teacher)
    call(handler, "create_question", {
        "lesson_id": lid, "kind": "open", "text": "Explain",
        "options": None, "correct_answer": "reference answer",
    }, teacher)
    return lid


# ---------- общие правила ----------

def test_unknown_cmd(env):
    handler, _ = env
    assert call(handler, "hack_the_server")["code"] == "UNKNOWN_CMD"


def test_cmd_not_a_string(env):
    handler, _ = env
    assert handler.dispatch({"cmd": 123})["code"] == "UNKNOWN_CMD"


def test_data_not_an_object(env):
    handler, _ = env
    assert handler.dispatch({"cmd": "login", "data": [1, 2]})["code"] == "BAD_REQUEST"


def test_requires_token(env):
    handler, _ = env
    assert call(handler, "list_lessons")["code"] == "SESSION_EXPIRED"
    assert call(handler, "list_lessons", token="fake-token")["code"] == "SESSION_EXPIRED"


def test_missing_field(env):
    handler, _ = env
    r = call(handler, "login", {"username": "sasha"})
    assert r["code"] == "BAD_REQUEST"


def test_wrong_type_field(env, teacher):
    handler, _ = env
    # True это bool, а не номер урока
    r = call(handler, "get_lesson", {"lesson_id": True}, teacher)
    assert r["code"] == "BAD_REQUEST"


# ---------- вход и выход ----------

def test_register_login_logout(env):
    handler, _ = env
    r = call(handler, "register", {"username": "sasha", "password": "password123"})
    assert r["status"] == "ok"

    r = call(handler, "login", {"username": "sasha", "password": "password123"})
    assert r["data"]["role"] == "student"
    assert r["data"]["username"] == "sasha"
    token = r["data"]["token"]

    assert call(handler, "list_lessons", token=token)["status"] == "ok"
    assert call(handler, "logout", token=token)["status"] == "ok"
    assert call(handler, "list_lessons", token=token)["code"] == "SESSION_EXPIRED"


def test_login_errors_pass_through(env):
    handler, _ = env
    r = call(handler, "login", {"username": "teacher", "password": "wrong-password"})
    assert r["code"] == "AUTH_FAILED"
    r = call(handler, "register", {"username": "teacher", "password": "password123"})
    assert r["code"] == "USERNAME_TAKEN"


def test_old_token_after_relogin(env, student):
    handler, _ = env
    new_token = login(handler, "sasha", "password123")
    assert call(handler, "list_lessons", token=student)["code"] == "SESSION_EXPIRED"
    assert call(handler, "list_lessons", token=new_token)["status"] == "ok"


# ---------- права доступа ----------

def test_student_cannot_create_lesson(env, student):
    handler, db = env
    r = call(handler, "create_lesson", {
        "title": "Hacked", "topic": "x", "content": "x", "order_num": 1
    }, student)
    assert r["code"] == "FORBIDDEN"
    assert db.list_lessons() == []


def test_student_cannot_see_answers_or_results(env, student, lesson_id):
    handler, _ = env
    assert call(handler, "list_questions", {"lesson_id": lesson_id}, student)["code"] == "FORBIDDEN"
    assert call(handler, "list_results", token=student)["code"] == "FORBIDDEN"


def test_teacher_cannot_submit_quiz(env, teacher, lesson_id):
    handler, _ = env
    r = call(handler, "submit_quiz", {"lesson_id": lesson_id, "answers": {}}, teacher)
    assert r["code"] == "FORBIDDEN"


# ---------- CRUD учителя ----------

def test_teacher_lesson_crud(env, teacher):
    handler, _ = env
    r = call(handler, "create_lesson", {
        "title": "SQLi", "topic": "sqli", "content": "text", "order_num": 1
    }, teacher)
    lid = r["data"]["id"]

    r = call(handler, "update_lesson", {
        "lesson_id": lid, "title": "SQLi 2", "topic": "sqli", "content": "new", "order_num": 2
    }, teacher)
    assert r["status"] == "ok"

    lesson = call(handler, "get_lesson", {"lesson_id": lid}, teacher)["data"]["lesson"]
    assert lesson["title"] == "SQLi 2"
    assert lesson["content"] == "new"

    assert len(call(handler, "list_lessons", token=teacher)["data"]["lessons"]) == 1
    assert call(handler, "delete_lesson", {"lesson_id": lid}, teacher)["status"] == "ok"
    assert call(handler, "get_lesson", {"lesson_id": lid}, teacher)["code"] == "NOT_FOUND"
    assert call(handler, "delete_lesson", {"lesson_id": lid}, teacher)["code"] == "NOT_FOUND"


def test_teacher_question_crud(env, teacher, lesson_id):
    handler, _ = env
    questions = call(handler, "list_questions", {"lesson_id": lesson_id}, teacher)["data"]["questions"]
    assert len(questions) == 3
    assert questions[0]["correct_answer"] == "A"

    qid = questions[0]["id"]
    r = call(handler, "update_question", {
        "question_id": qid, "text": "Q1 new", "options": ["A", "B", "C"], "correct_answer": "C"
    }, teacher)
    assert r["status"] == "ok"
    q = call(handler, "list_questions", {"lesson_id": lesson_id}, teacher)["data"]["questions"][0]
    assert q["text"] == "Q1 new"
    assert q["correct_answer"] == "C"

    assert call(handler, "delete_question", {"question_id": qid}, teacher)["status"] == "ok"
    assert call(handler, "delete_question", {"question_id": qid}, teacher)["code"] == "NOT_FOUND"


@pytest.mark.parametrize("bad", [
    {"kind": "choice", "options": ["A"], "correct_answer": "A"},             # меньше 2 вариантов
    {"kind": "choice", "options": ["A", "B", "C", "D", "E"], "correct_answer": "A"},  # больше 4
    {"kind": "choice", "options": ["A", "B"], "correct_answer": "Z"},        # ответа нет среди вариантов
    {"kind": "choice", "options": ["A", ""], "correct_answer": "A"},         # пустой вариант
    {"kind": "magic", "options": None, "correct_answer": "A"},               # неизвестный тип
])
def test_bad_question_rejected(env, teacher, lesson_id, bad):
    handler, _ = env
    data = {"lesson_id": lesson_id, "text": "Q?"}
    data.update(bad)
    assert call(handler, "create_question", data, teacher)["code"] == "BAD_REQUEST"


def test_question_for_missing_lesson(env, teacher):
    handler, _ = env
    r = call(handler, "create_question", {
        "lesson_id": 999, "kind": "open", "text": "Q?", "options": None, "correct_answer": "x"
    }, teacher)
    assert r["code"] == "NOT_FOUND"


def test_too_long_title(env, teacher):
    handler, _ = env
    r = call(handler, "create_lesson", {
        "title": "x" * 101, "topic": "t", "content": "c", "order_num": 1
    }, teacher)
    assert r["code"] == "BAD_REQUEST"


# ---------- квиз ученика ----------

def test_quiz_flow(env, student, lesson_id):
    handler, db = env

    quiz = call(handler, "get_quiz", {"lesson_id": lesson_id}, student)["data"]["questions"]
    assert len(quiz) == 3
    # правильные ответы ученику не отправляются
    assert all("correct_answer" not in q for q in quiz)

    q1, q2, q3 = quiz
    # ключи в JSON всегда строки, поэтому id вопроса передаём как строку
    answers = {str(q1["id"]): "A", str(q2["id"]): "C", str(q3["id"]): "my open answer"}
    r = call(handler, "submit_quiz", {"lesson_id": lesson_id, "answers": answers}, student)
    assert r["status"] == "ok"
    # баллы считаются только по вопросам с вариантами: 1 из 2
    assert r["data"]["score"] == 1
    assert r["data"]["total"] == 2
    results = {item["question_id"]: item["correct"] for item in r["data"]["results"]}
    assert results == {q1["id"]: True, q2["id"]: False, q3["id"]: None}

    progress = call(handler, "my_progress", token=student)["data"]["attempts"]
    assert len(progress) == 1
    assert progress[0]["lesson_title"] == "XSS"


def test_quiz_missing_answers_count_as_wrong(env, student, lesson_id):
    handler, _ = env
    r = call(handler, "submit_quiz", {"lesson_id": lesson_id, "answers": {}}, student)
    assert r["data"]["score"] == 0
    assert r["data"]["total"] == 2


def test_quiz_for_missing_lesson(env, student):
    handler, _ = env
    assert call(handler, "get_quiz", {"lesson_id": 999}, student)["code"] == "NOT_FOUND"
    r = call(handler, "submit_quiz", {"lesson_id": 999, "answers": {}}, student)
    assert r["code"] == "NOT_FOUND"


def test_teacher_sees_all_results(env, teacher, student, lesson_id):
    handler, _ = env
    call(handler, "submit_quiz", {"lesson_id": lesson_id, "answers": {}}, student)
    results = call(handler, "list_results", token=teacher)["data"]["attempts"]
    assert len(results) == 1
    assert results[0]["username"] == "sasha"
