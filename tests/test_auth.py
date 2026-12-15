from datetime import datetime, timedelta, timezone

import pytest

from server.auth import AuthManager, AuthError, MAX_FAILED_ATTEMPTS
from server.database import Database

IP = "127.0.0.1"


@pytest.fixture
def db(tmp_path):
    database = Database(str(tmp_path / "test.db"))
    database.init_schema()
    return database


@pytest.fixture
def auth(db):
    return AuthManager(db, pepper="test-pepper")


def test_empty_pepper_not_allowed(db):
    with pytest.raises(ValueError):
        AuthManager(db, pepper="")


def test_register_and_login(auth):
    user_id = auth.register("sasha", "password123")
    user = auth.login("sasha", "password123", IP)
    assert user == {"id": user_id, "username": "sasha", "role": "student"}


def test_password_not_stored_in_plain_text(auth, db):
    auth.register("sasha", "password123")
    row = db.get_user_by_username("sasha")
    assert b"password123" not in row["pw_hash"]
    assert len(row["salt"]) == 16
    assert len(row["pw_hash"]) == 32


def test_wrong_password(auth):
    auth.register("sasha", "password123")
    with pytest.raises(AuthError) as e:
        auth.login("sasha", "wrong-password", IP)
    assert e.value.code == "AUTH_FAILED"


def test_unknown_user_same_error(auth):
    # не раскрываем, существует ли такой логин
    with pytest.raises(AuthError) as e:
        auth.login("nobody", "password123", IP)
    assert e.value.code == "AUTH_FAILED"


def test_same_password_different_hash(auth, db):
    auth.register("user_one", "samepassword")
    auth.register("user_two", "samepassword")
    one = db.get_user_by_username("user_one")
    two = db.get_user_by_username("user_two")
    assert one["salt"] != two["salt"]
    assert one["pw_hash"] != two["pw_hash"]


def test_pepper_changes_hash(db):
    # один и тот же пароль и соль, но разный pepper: разный хэш
    a = AuthManager(db, pepper="pepper-a").hash_password("password123", b"0" * 16)
    b = AuthManager(db, pepper="pepper-b").hash_password("password123", b"0" * 16)
    assert a != b


def test_lock_after_5_failures(auth, db):
    auth.register("sasha", "password123")
    for _ in range(MAX_FAILED_ATTEMPTS):
        with pytest.raises(AuthError):
            auth.login("sasha", "wrong-password", IP)

    # даже правильный пароль не пускает, пока аккаунт заблокирован
    with pytest.raises(AuthError) as e:
        auth.login("sasha", "password123", IP)
    assert e.value.code == "ACCOUNT_LOCKED"

    # время блокировки прошло: вход снова работает
    user = db.get_user_by_username("sasha")
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    db.update_login_state(user["id"], 0, past)
    assert auth.login("sasha", "password123", IP)["username"] == "sasha"


def test_success_resets_counter(auth, db):
    auth.register("sasha", "password123")
    for _ in range(MAX_FAILED_ATTEMPTS - 1):
        with pytest.raises(AuthError):
            auth.login("sasha", "wrong-password", IP)
    auth.login("sasha", "password123", IP)
    assert db.get_user_by_username("sasha")["failed_attempts"] == 0


def test_injection_login(auth, db):
    auth.register("sasha", "password123")
    with pytest.raises(AuthError) as e:
        auth.login("' OR 1=1 --", "x", IP)
    assert e.value.code == "AUTH_FAILED"
    # пользователь на месте и ничего не изменилось
    assert db.get_user_by_username("sasha")["failed_attempts"] == 0


@pytest.mark.parametrize("username, password", [
    ("ab", "password123"),          # имя короче 3 символов
    ("a" * 21, "password123"),      # имя длиннее 20 символов
    ("bad name", "password123"),    # пробел в имени
    ("sasha'--", "password123"),    # спецсимволы в имени
    ("sasha", "short"),             # пароль короче 8 символов
    ("sasha", "x" * 65),            # пароль длиннее 64 символов
])
def test_register_validation(auth, username, password):
    with pytest.raises(AuthError) as e:
        auth.register(username, password)
    assert e.value.code == "BAD_REQUEST"


def test_username_taken(auth):
    auth.register("sasha", "password123")
    with pytest.raises(AuthError) as e:
        auth.register("sasha", "otherpassword")
    assert e.value.code == "USERNAME_TAKEN"


def test_create_teacher(auth):
    auth.create_teacher("teacher", "teacherpass1")
    assert auth.login("teacher", "teacherpass1", IP)["role"] == "teacher"


def test_login_logged(auth, db):
    auth.register("sasha", "password123")
    auth.login("sasha", "password123", IP)
    with pytest.raises(AuthError):
        auth.login("sasha", "wrong-password", IP)
    log = db.list_login_log()
    assert [row["success"] for row in log] == [1, 0]
    assert log[0]["ip"] == IP
