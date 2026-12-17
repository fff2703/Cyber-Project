import pytest

from common.config import Config
from server.auth import AuthManager
from server.database import Database
from server.seed import seed


@pytest.fixture
def setup(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    db.init_schema()
    auth = AuthManager(db, pepper="test-pepper")
    config = Config()
    config.admin_username = "teacher"
    config.admin_password = "teacherpass1"
    return db, auth, config


def test_seed_creates_teacher_and_lessons(setup):
    db, auth, config = setup
    seed(db, auth, config)

    assert auth.login("teacher", "teacherpass1", "127.0.0.1")["role"] == "teacher"

    lessons = db.list_lessons()
    assert len(lessons) == 3
    for lesson in lessons:
        assert len(db.get_questions(lesson["id"], include_answers=True)) == 3


def test_seed_twice_does_not_duplicate(setup):
    db, auth, config = setup
    seed(db, auth, config)
    seed(db, auth, config)
    assert len(db.list_lessons()) == 3


def test_seed_without_admin_password(setup):
    db, auth, config = setup
    config.admin_password = ""
    with pytest.raises(ValueError):
        seed(db, auth, config)
