import socket
import ssl

import pytest

from common.config import Config
from common.protocol import ok, recv_message, send_message
from server.server import Server
from tools.gen_cert import generate_cert


class PingHandler:
    """Простейший обработчик для теста: на каждое сообщение отвечает pong"""

    def __init__(self, sock, addr):
        self.sock = sock

    def run(self):
        while True:
            request = recv_message(self.sock)
            if request is None:
                return
            send_message(self.sock, ok({"pong": True}))


@pytest.fixture
def certs(tmp_path):
    cert = str(tmp_path / "server.crt")
    key = str(tmp_path / "server.key")
    generate_cert(cert, key)
    return cert, key


@pytest.fixture
def server(certs):
    config = Config()
    config.host = "127.0.0.1"
    config.port = 0  # 0 = операционная система сама выберет свободный порт
    config.cert_file, config.key_file = certs
    srv = Server(config, PingHandler)
    srv.start_in_thread()
    yield srv
    srv.stop()


def tls_connect(port, cafile):
    """Подключается так же, как будет подключаться настоящий клиент"""
    context = ssl.create_default_context(cafile=cafile)
    raw = socket.create_connection(("127.0.0.1", port), timeout=5)
    return context.wrap_socket(raw, server_hostname="localhost")


def test_tls_handshake(server, certs):
    sock = tls_connect(server.port, certs[0])
    send_message(sock, {"cmd": "ping"})
    assert recv_message(sock) == ok({"pong": True})
    # соединение действительно зашифровано
    assert sock.version() in ("TLSv1.2", "TLSv1.3")
    sock.close()


def test_plain_tcp_rejected(server, certs):
    # клиент без TLS шлёт обычные байты
    plain = socket.create_connection(("127.0.0.1", server.port), timeout=5)
    plain.sendall(b"\x00\x00\x00\x0f{\"cmd\":\"ping\"}")
    # сервер не смог сделать handshake и закрыл соединение:
    # либо обычным закрытием (recv вернёт b""), либо сбросом (RST),
    # если в сокете остались непрочитанные данные
    try:
        assert plain.recv(1024) == b""
    except ConnectionResetError:
        pass
    plain.close()

    # а сервер продолжает работать для нормальных клиентов
    sock = tls_connect(server.port, certs[0])
    send_message(sock, {"cmd": "ping"})
    assert recv_message(sock)["status"] == "ok"
    sock.close()


def test_silent_client_does_not_block_others(server, certs):
    # клиент подключился и молчит: handshake идёт в его потоке
    # и не мешает принимать других клиентов
    silent = socket.create_connection(("127.0.0.1", server.port), timeout=5)

    sock = tls_connect(server.port, certs[0])
    send_message(sock, {"cmd": "ping"})
    assert recv_message(sock)["status"] == "ok"

    sock.close()
    silent.close()


def test_wrong_certificate_rejected(server, tmp_path):
    # клиент доверяет другому сертификату: так выглядит подмена сервера (MITM)
    other_cert = str(tmp_path / "other.crt")
    generate_cert(other_cert, str(tmp_path / "other.key"))
    with pytest.raises(ssl.SSLCertVerificationError):
        tls_connect(server.port, other_cert)


def test_several_clients_at_once(server, certs):
    clients = [tls_connect(server.port, certs[0]) for _ in range(5)]
    for sock in clients:
        send_message(sock, {"cmd": "ping"})
    for sock in clients:
        assert recv_message(sock)["status"] == "ok"
        sock.close()


def test_cert_with_extra_ip(tmp_path):
    # для клиента на другом компьютере: сертификат действителен и для IP сервера в сети
    import ipaddress

    from cryptography import x509

    cert_path = str(tmp_path / "s.crt")
    generate_cert(cert_path, str(tmp_path / "s.key"), extra_ips=["192.168.1.20"])
    with open(cert_path, "rb") as f:
        cert = x509.load_pem_x509_certificate(f.read())
    san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    ips = san.get_values_for_type(x509.IPAddress)
    assert ipaddress.ip_address("192.168.1.20") in ips
    assert ipaddress.ip_address("127.0.0.1") in ips
