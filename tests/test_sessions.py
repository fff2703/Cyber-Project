import threading

from server.sessions import SessionManager

SASHA = {"id": 1, "username": "sasha", "role": "student"}


def test_create_and_get():
    sessions = SessionManager()
    token = sessions.create(SASHA)
    assert len(token) == 64
    assert sessions.get(token) == SASHA


def test_tokens_are_random():
    sessions = SessionManager()
    other = {"id": 2, "username": "dana", "role": "student"}
    assert sessions.create(SASHA) != sessions.create(other)


def test_second_login_invalidates_first():
    sessions = SessionManager()
    old_token = sessions.create(SASHA)
    new_token = sessions.create(SASHA)
    assert sessions.get(old_token) is None
    assert sessions.get(new_token) == SASHA


def test_remove():
    sessions = SessionManager()
    token = sessions.create(SASHA)
    sessions.remove(token)
    assert sessions.get(token) is None
    # повторное удаление не ломает программу
    sessions.remove(token)


def test_get_bad_token():
    sessions = SessionManager()
    assert sessions.get(None) is None
    assert sessions.get("not-a-real-token") is None
    assert sessions.get(12345) is None


def test_concurrent_create():
    sessions = SessionManager()
    tokens = {}

    def login(user_id):
        user = {"id": user_id, "username": f"user{user_id}", "role": "student"}
        tokens[user_id] = sessions.create(user)

    threads = [threading.Thread(target=login, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(tokens) == 10
    for user_id, token in tokens.items():
        assert sessions.get(token)["id"] == user_id
