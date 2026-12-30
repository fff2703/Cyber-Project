"""
Соединение клиента с сервером

Всё общение с сервером идёт только через этот класс:
GUI вызывает request("имя_команды", {данные}) и получает ответ-словарь
Класс сам подключается по TLS, добавляет токен и следит за входом/выходом
"""

import socket
import ssl
import threading

from common.protocol import ProtocolError, send_message, recv_message

# сколько секунд ждём ответа сервера
RESPONSE_TIMEOUT = 60  # сдача может постоять в очереди runner, плюс до 15 секунд на контейнер

# имя из сертификата сервера (см. tools/gen_cert.py)
SERVER_NAME = "localhost"


class ConnectionLost(Exception):
    """Нет связи с сервером: он выключен, сеть упала или соединение оборвалось"""


class ServerConnection:

    def __init__(self, host, port, cafile):
        self.host = host
        self.port = port
        # сертификат сервера, которому доверяем
        self.cafile = cafile
        self.sock = None

        # данные текущего входа, None = пользователь не вошёл
        self.token = None
        self.role = None
        self.username = None

        # GUI может отправить два запроса из разных потоков одновременно,
        # замок не даёт их байтам перемешаться в одном сокете
        self.lock = threading.Lock()

    def connect(self):
        """Подключается к серверу и проверяет его сертификат"""
        # create_default_context включает проверку сертификата и имени сервера
        context = ssl.create_default_context(cafile=self.cafile)
        context.minimum_version = ssl.TLSVersion.TLSv1_2

        try:
            raw = socket.create_connection((self.host, self.port), timeout=RESPONSE_TIMEOUT)
        except OSError as e:
            raise ConnectionLost(f"Cannot connect to server: {e}")

        try:
            # здесь происходит TLS handshake и проверка сертификата
            self.sock = context.wrap_socket(raw, server_hostname=SERVER_NAME)
        except ssl.SSLCertVerificationError:
            # сертификат не тот: возможно, кто-то подменил сервер (MITM)
            # это НЕ обычный обрыв связи, поэтому ошибку не прячем
            raw.close()
            raise
        except OSError as e:
            raw.close()
            raise ConnectionLost(f"TLS handshake failed: {e}")

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def request(self, cmd, data=None):
        """
        Отправляет команду и возвращает ответ сервера
        Ответ всегда словарь: {"status": "ok", ...} или {"status": "error", ...}
        Если связи нет, бросает ConnectionLost
        """
        with self.lock:
            if self.sock is None:
                self.connect()

            message = {"cmd": cmd, "token": self.token, "data": data or {}}
            try:
                send_message(self.sock, message)
                response = recv_message(self.sock)
            except (OSError, ProtocolError) as e:
                # соединение сломано: закрываем, следующий запрос переподключится
                # токен не сбрасываем: сессия на сервере может быть ещё жива
                self.close()
                raise ConnectionLost(f"Connection lost: {e}")

            if response is None:
                self.close()
                raise ConnectionLost("Server closed the connection")

            self._update_login_state(cmd, response)
            return response

    def _update_login_state(self, cmd, response):
        """Запоминает или забывает данные входа по ответу сервера"""
        if response.get("status") == "ok" and cmd == "login":
            self.token = response["data"]["token"]
            self.role = response["data"]["role"]
            self.username = response["data"]["username"]
        elif cmd == "logout" or response.get("code") == "SESSION_EXPIRED":
            self.token = None
            self.role = None
            self.username = None
