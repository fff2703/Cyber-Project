"""
Общие фикстуры для тестов
pytest сам находит этот файл и даёт его фикстуры всем тестам в папке
"""

import pytest

from common.config import Config
from server.auth import AuthManager
from server.client_handler import ClientHandler
from server.database import Database
from server.seed import seed
from server.server import Server
from server.sessions import SessionManager
from tests.fakes import FakeRunner
from tools.gen_cert import generate_cert


@pytest.fixture
def live_server(tmp_path):
    """
    Настоящий сервер с TLS, базой и стартовыми уроками
    Учитель: teacher / teacherpass1
    srv.port - порт, srv.cafile - сертификат для клиента
    """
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
    runner = FakeRunner()

    def make_handler(sock, addr):
        return ClientHandler(sock, addr, db, auth, sessions, runner=runner)

    srv = Server(config, make_handler)
    srv.start_in_thread()
    srv.cafile = cert
    yield srv
    srv.stop()


@pytest.fixture
def docker_runner():
    """
    Настоящий Runner с настоящим Docker
    Если Docker не запущен или образ песочницы не собран, тест пропускается
    """
    try:
        import docker
        client = docker.from_env()
        client.ping()
        client.images.get("codecell-sandbox")
    except Exception:
        pytest.skip("Docker or codecell-sandbox image is not available")

    from runner.runner import Runner
    return Runner(client, "test-token")
