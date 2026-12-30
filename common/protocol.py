"""
Протокол обмена сообщениями между клиентом и сервером

Каждое сообщение выглядит так:
    [4 байта: длина тела] [тело: JSON в кодировке UTF-8]

Зачем длина в начале: TCP передаёт поток байтов, а не отдельные сообщения
Одно сообщение может прийти кусками, а два сообщения могут склеиться
Зная длину, мы точно знаем, сколько байт нужно дочитать
"""

import json
import struct

# максимальный размер тела сообщения: 64 KB
# защищает сервер от клиента, который пришлёт гигантские данные
MAX_MESSAGE_SIZE = 64 * 1024

# канал сервер <-> runner внутренний, а вывод 20 тестов бывает больше 64 KB,
# поэтому там свой лимит побольше
RUNNER_MESSAGE_MAX = 1024 * 1024

# формат заголовка для struct:
# "!" = порядок байтов сети (big-endian), "I" = беззнаковое целое 4 байта
HEADER_FORMAT = "!I"
HEADER_SIZE = 4


class ProtocolError(Exception):
    """Ошибка в формате сообщения, code говорит, что именно не так"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def recv_exact(sock, n):
    """
    Читает из сокета ровно n байт
    Возвращает None, если соединение закрылось раньше, чем пришёл хоть один байт
    """
    data = b""
    while len(data) < n:
        # recv может вернуть меньше, чем просили, поэтому крутимся в цикле
        chunk = sock.recv(n - len(data))
        if chunk == b"":
            # пустой результат значит, что другая сторона закрыла соединение
            if data == b"":
                return None
            raise ProtocolError("BAD_REQUEST", "Connection closed in the middle of a message")
        data += chunk
    return data


def send_message(sock, obj):
    """Превращает словарь в JSON и отправляет вместе с заголовком длины"""
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    header = struct.pack(HEADER_FORMAT, len(body))
    # sendall отправляет все байты, даже если сеть берёт их частями
    sock.sendall(header + body)


def recv_message(sock, max_size=MAX_MESSAGE_SIZE):
    """
    Принимает одно сообщение и возвращает его как словарь
    Возвращает None, если клиент спокойно закрыл соединение
    max_size - самое большое разрешённое тело сообщения
    """
    header = recv_exact(sock, HEADER_SIZE)
    if header is None:
        return None

    # unpack всегда возвращает кортеж, нам нужен первый элемент
    length = struct.unpack(HEADER_FORMAT, header)[0]

    # проверяем длину ДО того, как читать тело
    if length > max_size:
        raise ProtocolError("MSG_TOO_LARGE", "Message is too large")

    body = recv_exact(sock, length)
    if body is None:
        raise ProtocolError("BAD_REQUEST", "Message body is missing")

    try:
        obj = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProtocolError("BAD_REQUEST", "Message is not valid JSON")

    # по нашему протоколу сообщение всегда словарь
    if not isinstance(obj, dict):
        raise ProtocolError("BAD_REQUEST", "Message must be a JSON object")

    return obj


def ok(data=None):
    """Готовый успешный ответ сервера"""
    if data is None:
        data = {}
    return {"status": "ok", "data": data}


def error(code, message):
    """Готовый ответ сервера с ошибкой"""
    return {"status": "error", "code": code, "message": message}
