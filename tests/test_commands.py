"""Тесты команд: dispatch вызывается напрямую, без сети"""

import json
import threading
import time

import pytest

from server.auth import AuthManager
from server.client_handler import ClientHandler
from server.database import Database
from server.sessions import SessionManager
from tests.fakes import FakeRunner

ADDR = ("127.0.0.1", 50000)


@pytest.fixture
def env(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    db.init_schema()
    auth = AuthManager(db, pepper="test-pepper")
    sessions = SessionManager()
    auth.create_teacher("teacher", "teacherpass1")
    handler = ClientHandler(None, ADDR, db, auth, sessions, runner=FakeRunner())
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
    handler, _ = env
    r = call(handler, "create_lesson", {
        "title": "Loops", "topic": "loops", "content": "text", "order_num": 1
    }, teacher)
    return r["data"]["id"]


def task_data(lesson_id, **changes):
    """Задача "удвой число": один видимый и один скрытый тест"""
    data = {
        "task_id": None, "lesson_id": lesson_id, "title": "Double", "statement": "Print n * 2",
        "starter_code": "n = int(input())\n", "order_num": 1,
        "tests": [
            {"input": "2", "expected_output": "4", "is_hidden": False},
            {"input": "50", "expected_output": "100", "is_hidden": True},
        ],
    }
    data.update(changes)
    return data


@pytest.fixture
def task_id(env, teacher, lesson_id):
    handler, _ = env
    r = call(handler, "save_task", task_data(lesson_id), teacher)
    assert r["status"] == "ok", r
    return r["data"]["id"]


GOOD = "print(int(input()) * 2)"
ONLY_VISIBLE = "n = int(input())\nprint(4 if n == 2 else 0)"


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


def test_student_cannot_use_teacher_commands(env, student, lesson_id, task_id):
    handler, _ = env
    assert call(handler, "save_task", task_data(lesson_id), student)["code"] == "FORBIDDEN"
    assert call(handler, "delete_task", {"task_id": task_id}, student)["code"] == "FORBIDDEN"
    assert call(handler, "list_submissions", token=student)["code"] == "FORBIDDEN"
    assert call(handler, "run_custom", {"code": "print(1)", "input": ""}, student)["code"] == "FORBIDDEN"


def test_teacher_cannot_submit(env, teacher, task_id):
    handler, _ = env
    r = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, teacher)
    assert r["code"] == "FORBIDDEN"


# ---------- CRUD учителя ----------

def test_teacher_lesson_crud(env, teacher):
    handler, _ = env
    r = call(handler, "create_lesson", {
        "title": "Loops", "topic": "loops", "content": "text", "order_num": 1,
        "video_url": "https://example.com/video",
    }, teacher)
    lid = r["data"]["id"]

    r = call(handler, "update_lesson", {
        "lesson_id": lid, "title": "Loops 2", "topic": "loops", "content": "new", "order_num": 2
    }, teacher)
    assert r["status"] == "ok"

    lesson = call(handler, "get_lesson", {"lesson_id": lid}, teacher)["data"]["lesson"]
    assert lesson["title"] == "Loops 2"
    assert lesson["content"] == "new"
    # video_url не прислали при изменении: ссылка стала пустой
    assert lesson["video_url"] == ""
    assert lesson["tasks"] == []

    assert len(call(handler, "list_lessons", token=teacher)["data"]["lessons"]) == 1
    assert call(handler, "delete_lesson", {"lesson_id": lid}, teacher)["status"] == "ok"
    assert call(handler, "get_lesson", {"lesson_id": lid}, teacher)["code"] == "NOT_FOUND"
    assert call(handler, "delete_lesson", {"lesson_id": lid}, teacher)["code"] == "NOT_FOUND"


@pytest.mark.parametrize("url", ["http://example.com", "javascript:alert(1)", "file:///etc/passwd", 5])
def test_bad_video_url_rejected(env, teacher, url):
    handler, _ = env
    r = call(handler, "create_lesson", {
        "title": "L", "topic": "t", "content": "c", "order_num": 1, "video_url": url
    }, teacher)
    assert r["code"] == "BAD_REQUEST"


def test_too_long_title(env, teacher):
    handler, _ = env
    r = call(handler, "create_lesson", {
        "title": "x" * 101, "topic": "t", "content": "c", "order_num": 1
    }, teacher)
    assert r["code"] == "BAD_REQUEST"


def test_teacher_task_crud(env, teacher, lesson_id, task_id):
    handler, _ = env
    lesson = call(handler, "get_lesson", {"lesson_id": lesson_id}, teacher)["data"]["lesson"]
    assert lesson["tasks"] == [{"id": task_id, "title": "Double", "order_num": 1}]

    # учитель видит все тесты, включая скрытые
    task = call(handler, "get_task", {"task_id": task_id}, teacher)["data"]["task"]
    assert len(task["tests"]) == 2
    assert task["tests"][1]["is_hidden"] is True

    changed = task_data(lesson_id, task_id=task_id, title="Triple", tests=[
        {"input": "1", "expected_output": "3", "is_hidden": False},
    ])
    assert call(handler, "save_task", changed, teacher)["data"]["id"] == task_id
    task = call(handler, "get_task", {"task_id": task_id}, teacher)["data"]["task"]
    assert task["title"] == "Triple"
    assert len(task["tests"]) == 1

    assert call(handler, "delete_task", {"task_id": task_id}, teacher)["status"] == "ok"
    assert call(handler, "get_task", {"task_id": task_id}, teacher)["code"] == "NOT_FOUND"
    assert call(handler, "delete_task", {"task_id": task_id}, teacher)["code"] == "NOT_FOUND"
    assert call(handler, "save_task", changed, teacher)["code"] == "NOT_FOUND"


@pytest.mark.parametrize("changes", [
    {"tests": []},                                                     # нет тестов
    {"tests": [{"input": "1", "expected_output": "2", "is_hidden": False}] * 21},  # больше 20
    {"tests": [{"input": "1", "expected_output": "2"}]},               # нет is_hidden
    {"tests": [{"input": 1, "expected_output": "2", "is_hidden": False}]},  # вход не текст
    {"tests": [{"input": "x" * 4097, "expected_output": "2", "is_hidden": False}]},
    {"tests": "not a list"},
    {"title": ""},
    {"statement": "x" * 5001},
    {"starter_code": "x" * (10 * 1024 + 1)},
    {"task_id": "abc"},
])
def test_bad_task_rejected(env, teacher, lesson_id, changes):
    handler, _ = env
    r = call(handler, "save_task", task_data(lesson_id, **changes), teacher)
    assert r["code"] == "BAD_REQUEST"


def test_task_for_missing_lesson(env, teacher):
    handler, _ = env
    r = call(handler, "save_task", task_data(999), teacher)
    assert r["code"] == "NOT_FOUND"


# ---------- ученик: задачи и сдачи ----------

def test_student_get_task_hides_hidden_tests(env, student, task_id):
    handler, _ = env
    task = call(handler, "get_task", {"task_id": task_id}, student)["data"]["task"]
    assert task["statement"] == "Print n * 2"
    assert task["starter_code"] == "n = int(input())\n"
    # только видимый тест, скрытого ученик не получает вообще
    assert task["tests"] == [{"input": "2", "expected_output": "4"}]


def test_submit_scores_with_hidden(env, student, task_id):
    handler, db = env
    r = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)
    assert r["status"] == "ok", r
    data = r["data"]
    assert (data["passed"], data["total"]) == (2, 2)
    assert data["ai_pending"] is False

    visible, hidden = data["tests"]
    assert visible["input"] == "2"
    assert visible["stdout"] == "4\n"
    # у скрытого теста ученик видит только статус
    assert hidden == {"n": 2, "hidden": True, "status": "ok", "passed": True}

    sub = db.get_submission(data["submission_id"])
    assert sub["code"] == GOOD
    assert sub["passed"] == 2


def test_hardcoded_answer_fails_hidden(env, student, task_id):
    handler, _ = env
    r = call(handler, "submit_code", {"task_id": task_id, "code": ONLY_VISIBLE}, student)
    assert (r["data"]["passed"], r["data"]["total"]) == (1, 2)


def test_submit_splits_visible_and_hidden_requests(env, student, task_id):
    handler, _ = env
    call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)
    calls = sorted(inputs for code, inputs in handler.runner.calls)
    # два отдельных запуска: в одном только видимые входы, в другом только скрытые
    assert calls == [["2"], ["50"]]
    # ожидаемые ответы не ушли в runner ни разу
    for code, inputs in handler.runner.calls:
        assert "4" not in inputs and "100" not in inputs


def test_run_check_only_visible_not_saved(env, student, task_id):
    handler, db = env
    r = call(handler, "run_check", {"task_id": task_id, "code": GOOD}, student)
    assert r["status"] == "ok", r
    assert len(r["data"]["tests"]) == 1
    assert r["data"]["tests"][0]["passed"] is True
    assert handler.runner.calls == [(GOOD, ["2"])]
    assert db.list_best_results() == []


def test_error_shows_traceback(env, student, task_id):
    handler, _ = env
    r = call(handler, "submit_code", {"task_id": task_id, "code": "print(1/0)"}, student)
    visible = r["data"]["tests"][0]
    assert visible["status"] == "error"
    assert "ZeroDivisionError" in visible["stderr"]
    assert r["data"]["passed"] == 0


def test_busy_when_check_running(env, student, task_id):
    handler, _ = env
    handler.runner.gate = threading.Event()
    results = []
    first = threading.Thread(target=lambda: results.append(
        call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)))
    first.start()
    time.sleep(0.2)

    # первая проверка ещё идёт: вторая получает BUSY
    second = call(handler, "run_check", {"task_id": task_id, "code": GOOD}, student)
    assert second["code"] == "BUSY"

    handler.runner.gate.set()
    first.join(10)
    assert results[0]["status"] == "ok"


def test_runner_down_not_saved_and_released(env, student, task_id):
    handler, db = env
    handler.runner.down = True
    r = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)
    assert r["code"] == "RUNNER_DOWN"
    assert db.list_best_results() == []

    # ученик не "застрял": когда runner вернулся, сдача проходит
    handler.runner.down = False
    r = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)
    assert r["status"] == "ok"


def test_code_too_long(env, student, task_id):
    handler, _ = env
    r = call(handler, "submit_code", {"task_id": task_id, "code": "x" * (10 * 1024 + 1)}, student)
    assert r["code"] == "BAD_REQUEST"
    assert handler.runner.calls == []


def test_submit_missing_task(env, student):
    handler, _ = env
    assert call(handler, "submit_code", {"task_id": 999, "code": GOOD}, student)["code"] == "NOT_FOUND"


def test_student_cannot_read_other_submission(env, student, task_id):
    handler, _ = env
    sub_id = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)["data"]["submission_id"]

    call(handler, "register", {"username": "dana", "password": "password123"})
    dana = login(handler, "dana", "password123")
    assert call(handler, "get_submission", {"submission_id": sub_id}, dana)["code"] == "NOT_FOUND"

    # свою сдачу видит, скрытые тесты без деталей
    mine = call(handler, "get_submission", {"submission_id": sub_id}, student)["data"]["submission"]
    assert mine["code"] == GOOD
    assert mine["tests"][1] == {"n": 2, "hidden": True, "status": "ok", "passed": True}


def test_teacher_sees_full_results(env, teacher, student, task_id):
    handler, _ = env
    sub_id = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)["data"]["submission_id"]
    sub = call(handler, "get_submission", {"submission_id": sub_id}, teacher)["data"]["submission"]
    assert sub["username"] == "sasha"
    assert sub["tests"][1]["input"] == "50"
    assert sub["tests"][1]["expected"] == "100"


def test_comment_and_progress(env, teacher, student, task_id):
    handler, _ = env
    call(handler, "submit_code", {"task_id": task_id, "code": ONLY_VISIBLE}, student)
    sub_id = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)["data"]["submission_id"]

    r = call(handler, "comment_submission", {"submission_id": sub_id, "comment": "Nice!"}, teacher)
    assert r["status"] == "ok"
    sub = call(handler, "get_submission", {"submission_id": sub_id}, student)["data"]["submission"]
    assert sub["teacher_comment"] == "Nice!"

    progress = call(handler, "my_progress", token=student)["data"]["results"]
    assert len(progress) == 1
    assert (progress[0]["best_passed"], progress[0]["total"], progress[0]["attempts"]) == (2, 2, 2)

    everyone = call(handler, "list_submissions", token=teacher)["data"]["results"]
    assert everyone[0]["username"] == "sasha"
    assert everyone[0]["last_submission_id"] == sub_id

    r = call(handler, "comment_submission", {"submission_id": 999, "comment": "x"}, teacher)
    assert r["code"] == "NOT_FOUND"


def test_teacher_run_custom(env, teacher):
    handler, _ = env
    r = call(handler, "run_custom", {"code": "print(input() + '!')", "input": "hi"}, teacher)
    assert r["data"]["result"] == {"status": "ok", "stdout": "hi!\n", "stderr": ""}


# ---------- AI-отзыв ----------

REVIEW = {"works": "Reads input.", "problem": "", "hint": "Try bigger numbers.", "style": "Fine."}


def enable_ai(handler, calls=None, answer=REVIEW, gate=None):
    """Включает AI с подделкой вместо настоящего API"""
    from server.ai_tutor import AITutor

    def fake_llm(system, prompt):
        if calls is not None:
            calls.append(prompt)
        if gate is not None:
            gate.wait(5)
        return json.dumps(answer)

    handler.ai_tutor = AITutor(api_key=None, call_llm=fake_llm)


def wait_reviews(handler):
    for thread in handler.review_threads:
        thread.join(10)


def test_ai_off_ai_pending_false(env, student, task_id):
    handler, _ = env
    r = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)
    assert r["data"]["ai_pending"] is False
    assert handler.review_threads == []


def test_submit_saves_ai_feedback(env, student, task_id):
    handler, _ = env
    calls = []
    enable_ai(handler, calls)
    r = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)
    # ответ ученику приходит сразу, отзыв пишется в фоне
    assert r["data"]["ai_pending"] is True
    wait_reviews(handler)

    sub = call(handler, "get_submission", {"submission_id": r["data"]["submission_id"]}, student)
    assert sub["data"]["submission"]["ai_feedback"] == REVIEW
    assert len(calls) == 1
    # входы скрытого теста не попали в запрос к AI
    assert "50" not in calls[0]


def test_feedback_cache_skips_api(env, student, task_id):
    handler, _ = env
    calls = []
    enable_ai(handler, calls)
    call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)
    wait_reviews(handler)
    r = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)
    wait_reviews(handler)

    # тот же код второй раз: отзыв взят из базы, API не вызывался
    assert len(calls) == 1
    sub = call(handler, "get_submission", {"submission_id": r["data"]["submission_id"]}, student)
    assert sub["data"]["submission"]["ai_feedback"] == REVIEW


def test_bad_ai_answer_leaves_no_feedback(env, student, task_id):
    handler, _ = env
    enable_ai(handler, answer={"works": 1})
    r = call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)
    wait_reviews(handler)
    sub = call(handler, "get_submission", {"submission_id": r["data"]["submission_id"]}, student)
    assert sub["data"]["submission"]["ai_feedback"] is None
    # балл от AI не зависит
    assert sub["data"]["submission"]["passed"] == 2


def test_review_after_task_deleted(env, teacher, student, task_id):
    handler, _ = env
    gate = threading.Event()
    enable_ai(handler, gate=gate)
    call(handler, "submit_code", {"task_id": task_id, "code": GOOD}, student)

    # пока AI думает, учитель удаляет задачу
    assert call(handler, "delete_task", {"task_id": task_id}, teacher)["status"] == "ok"
    gate.set()
    wait_reviews(handler)

    # сервер работает дальше как обычно
    assert call(handler, "list_lessons", token=student)["status"] == "ok"
