import ssl

import pytest

from client.connection import ServerConnection, ConnectionLost
from tools.gen_cert import generate_cert


@pytest.fixture
def conn(live_server):
    connection = ServerConnection("127.0.0.1", live_server.port, live_server.cafile)
    connection.connect()
    yield connection
    connection.close()


def test_login_sets_token(conn):
    assert conn.token is None
    r = conn.request("login", {"username": "teacher", "password": "teacherpass1"})
    assert r["status"] == "ok"
    assert conn.token == r["data"]["token"]
    assert conn.role == "teacher"
    assert conn.username == "teacher"


def test_token_sent_automatically(conn):
    conn.request("login", {"username": "teacher", "password": "teacherpass1"})
    # токен не передаём руками: connection добавляет его сам
    r = conn.request("list_lessons")
    assert len(r["data"]["lessons"]) == 3


def test_failed_login_keeps_token_empty(conn):
    r = conn.request("login", {"username": "teacher", "password": "wrong-password"})
    assert r["code"] == "AUTH_FAILED"
    assert conn.token is None


def test_logout_clears_token(conn):
    conn.request("login", {"username": "teacher", "password": "teacherpass1"})
    assert conn.request("logout")["status"] == "ok"
    assert conn.token is None
    assert conn.role is None


def test_session_expired_clears_token(live_server):
    first = ServerConnection("127.0.0.1", live_server.port, live_server.cafile)
    second = ServerConnection("127.0.0.1", live_server.port, live_server.cafile)
    first.request("login", {"username": "teacher", "password": "teacherpass1"})
    # тот же пользователь вошёл со второго клиента
    second.request("login", {"username": "teacher", "password": "teacherpass1"})

    assert first.request("list_lessons")["code"] == "SESSION_EXPIRED"
    assert first.token is None
    first.close()
    second.close()


def test_connects_automatically(live_server):
    # connect() не вызывали: первый запрос сам подключается
    connection = ServerConnection("127.0.0.1", live_server.port, live_server.cafile)
    assert connection.request("list_lessons")["code"] == "SESSION_EXPIRED"
    connection.close()


def test_reconnect_keeps_session(conn):
    conn.request("login", {"username": "teacher", "password": "teacherpass1"})
    # имитируем обрыв сети
    conn.sock.close()
    with pytest.raises(ConnectionLost):
        conn.request("list_lessons")
    # следующий запрос переподключается, сессия на сервере ещё жива
    assert conn.request("list_lessons")["status"] == "ok"


def test_wrong_cafile_fails(live_server, tmp_path):
    # клиент доверяет другому сертификату: так выглядит подмена сервера (MITM)
    other_cert = str(tmp_path / "other.crt")
    generate_cert(other_cert, str(tmp_path / "other.key"))
    connection = ServerConnection("127.0.0.1", live_server.port, other_cert)
    with pytest.raises(ssl.SSLCertVerificationError):
        connection.connect()


def test_server_down_raises_connection_lost(tmp_path):
    cert = str(tmp_path / "server.crt")
    generate_cert(cert, str(tmp_path / "server.key"))
    # на порту 1 никто не слушает
    connection = ServerConnection("127.0.0.1", 1, cert)
    with pytest.raises(ConnectionLost):
        connection.connect()
