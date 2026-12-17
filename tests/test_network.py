"""Тесты через настоящую сеть: сервер + TLS + ClientHandler"""

import socket
import ssl
import struct
import threading

import pytest

from common.config import Config
from common.protocol import MAX_MESSAGE_SIZE, send_message, recv_message
from server.auth import AuthManager
from server.client_handler import ClientHandler
from server.database import Database
from server.seed import seed
from server.server import Server
from server.sessions import SessionManager
from tools.gen_cert import generate_cert


@pytest.fixture
def server(tmp_path):
    cert = str(tmp_path / "server.crt")
    key = str(tmp_path / "server.key")
    generate_cert(cert, key)

    config = Config()
    config.host = "127.0.0.1"
    config.port = 0
    config.cert_file, config.key_file = cert, key
    config.admin_username = "teacher"
    config.admin_password = "teacherpass1"

    db = Database(str(tmp_path / "test.db"))
    db.init_schema()
    auth = AuthManager(db, pepper="test-pepper")
    sessions = SessionManager()
    seed(db, auth, config)

    def make_handler(sock, addr):
        return ClientHandler(sock, addr, db, auth, sessions)

    srv = Server(config, make_handler)
    srv.start_in_thread()
    srv.cafile = cert
    yield srv
    srv.stop()


def connect(srv):
    context = ssl.create_default_context(cafile=srv.cafile)
    raw = socket.create_connection(("127.0.0.1", srv.port), timeout=10)
    return context.wrap_socket(raw, server_hostname="localhost")


def request(sock, cmd, data=None, token=None):
    send_message(sock, {"cmd": cmd, "token": token, "data": data or {}})
    return recv_message(sock)


def test_full_session(server):
    sock = connect(server)
    assert request(sock, "register", {"username": "sasha", "password": "password123"})["status"] == "ok"
    token = request(sock, "login", {"username": "sasha", "password": "password123"})["data"]["token"]
    lessons = request(sock, "list_lessons", token=token)["data"]["lessons"]
    assert len(lessons) == 3
    sock.close()


def test_three_clients_parallel(server):
    errors = []

    def student_work(name):
        try:
            sock = connect(server)
            request(sock, "register", {"username": name, "password": "password123"})
            token = request(sock, "login", {"username": name, "password": "password123"})["data"]["token"]
            lesson_id = request(sock, "list_lessons", token=token)["data"]["lessons"][0]["id"]
            quiz = request(sock, "get_quiz", {"lesson_id": lesson_id}, token)["data"]["questions"]
            answers = {str(q["id"]): "answer" for q in quiz}
            r = request(sock, "submit_quiz", {"lesson_id": lesson_id, "answers": answers}, token)
            if r["status"] != "ok":
                errors.append(r)
            sock.close()
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=student_work, args=(f"student{i}",)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []

    # учитель видит попытки всех трёх учеников
    sock = connect(server)
    token = request(sock, "login", {"username": "teacher", "password": "teacherpass1"})["data"]["token"]
    attempts = request(sock, "list_results", token=token)["data"]["attempts"]
    assert sorted(a["username"] for a in attempts) == ["student0", "student1", "student2"]
    sock.close()


def test_client_disconnect_mid_message(server):
    broken = connect(server)
    # заголовок обещает 100 байт, а отправляем 10 и закрываем соединение
    broken.sendall(struct.pack("!I", 100) + b"0123456789")
    broken.close()

    # сервер не упал, следующий клиент работает
    sock = connect(server)
    assert request(sock, "list_lessons")["code"] == "SESSION_EXPIRED"
    sock.close()


def test_oversized_message_closes_only_that_client(server):
    normal = connect(server)
    attacker = connect(server)

    attacker.sendall(struct.pack("!I", MAX_MESSAGE_SIZE + 1))
    assert recv_message(attacker)["code"] == "MSG_TOO_LARGE"
    # после этого сервер закрыл соединение с этим клиентом
    assert recv_message(attacker) is None
    attacker.close()

    # другой клиент продолжает работать
    assert request(normal, "list_lessons")["code"] == "SESSION_EXPIRED"
    normal.close()


def test_bad_json_keeps_connection(server):
    sock = connect(server)
    body = b"not json at all"
    sock.sendall(struct.pack("!I", len(body)) + body)
    assert recv_message(sock)["code"] == "BAD_REQUEST"
    # то же соединение продолжает работать
    assert request(sock, "list_lessons")["code"] == "SESSION_EXPIRED"
    sock.close()
