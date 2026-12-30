"""
Тесты стартовых данных
Главная проверка: эталонное решение каждой задачи проходит все её тесты,
а заготовка нет. Так ошибка в тесте задачи не дойдёт до учеников
"""

import pytest

from common.config import Config
from sandbox.sandbox_main import run_all
from server.auth import AuthManager
from server.checker import count_passed, grade
from server.database import Database
from server.seed import LESSONS, seed

ALL_TASKS = [task for lesson in LESSONS for task in lesson["tasks"]]
TASK_IDS = [task["title"] for task in ALL_TASKS]


@pytest.fixture
def setup(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    db.init_schema()
    auth = AuthManager(db, pepper="test-pepper")
    config = Config()
    config.admin_username = "teacher"
    config.admin_password = "teacherpass1"
    return db, auth, config


def as_db_tests(task):
    """Тесты задачи в том же виде, что возвращает Database.get_tests"""
    return [
        {"input": test[0], "expected_output": test[1], "is_hidden": test[2]}
        for test in task["tests"]
    ]


def check(code, task, workdir):
    tests = as_db_tests(task)
    outputs = run_all(code, [t["input"] for t in tests], workdir=str(workdir))
    return count_passed(grade(tests, outputs)), len(tests)


def test_seed_creates_teacher_and_lessons(setup):
    db, auth, config = setup
    seed(db, auth, config)

    assert auth.login("teacher", "teacherpass1", "127.0.0.1")["role"] == "teacher"

    lessons = db.list_lessons()
    assert len(lessons) == 8
    for lesson in lessons:
        assert lesson["video_url"] == ""
        tasks = db.list_tasks(lesson["id"])
        assert 2 <= len(tasks) <= 3
        for task in tasks:
            tests = db.get_tests(task["id"])
            # в каждой задаче есть и видимый, и скрытый тест
            assert any(t["is_hidden"] for t in tests)
            assert any(not t["is_hidden"] for t in tests)


@pytest.mark.parametrize("task", ALL_TASKS, ids=TASK_IDS)
def test_every_solution_passes(task, tmp_path):
    passed, total = check(task["solution"], task, tmp_path)
    assert passed == total


@pytest.mark.parametrize("task", ALL_TASKS, ids=TASK_IDS)
def test_every_starter_fails(task, tmp_path):
    passed, total = check(task["starter"], task, tmp_path)
    assert passed < total


def test_seed_twice_does_not_duplicate(setup):
    db, auth, config = setup
    seed(db, auth, config)
    seed(db, auth, config)
    assert len(db.list_lessons()) == 8


def test_seed_without_admin_password(setup):
    db, auth, config = setup
    config.admin_password = ""
    with pytest.raises(ValueError):
        seed(db, auth, config)
