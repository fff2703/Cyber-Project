import socket
import struct

import pytest

from common.protocol import (
    MAX_MESSAGE_SIZE,
    ProtocolError,
    send_message,
    recv_message,
    ok,
    error,
)


@pytest.fixture
def pair():
    # socketpair даёт два уже соединённых сокета: что пишем в a, читаем из b
    a, b = socket.socketpair()
    yield a, b
    a.close()
    b.close()


def test_roundtrip(pair):
    a, b = pair
    send_message(a, {"cmd": "ping"})
    assert recv_message(b) == {"cmd": "ping"}


def test_fragmented(pair):
    # имитируем TCP, который режет данные на кусочки по 1 байту
    a, b = pair
    body = '{"x": "привет"}'.encode("utf-8")
    raw = struct.pack("!I", len(body)) + body
    for i in range(len(raw)):
        a.sendall(raw[i:i + 1])
    assert recv_message(b) == {"x": "привет"}


def test_too_large_header(pair):
    a, b = pair
    a.sendall(struct.pack("!I", MAX_MESSAGE_SIZE + 1))
    with pytest.raises(ProtocolError) as e:
        recv_message(b)
    assert e.value.code == "MSG_TOO_LARGE"


def test_bad_json(pair):
    a, b = pair
    body = b"this is not json"
    a.sendall(struct.pack("!I", len(body)) + body)
    with pytest.raises(ProtocolError) as e:
        recv_message(b)
    assert e.value.code == "BAD_REQUEST"


def test_json_but_not_object(pair):
    # [1, 2, 3] это валидный JSON, но не словарь
    a, b = pair
    body = b"[1, 2, 3]"
    a.sendall(struct.pack("!I", len(body)) + body)
    with pytest.raises(ProtocolError) as e:
        recv_message(b)
    assert e.value.code == "BAD_REQUEST"


def test_closed_returns_none(pair):
    a, b = pair
    a.close()
    assert recv_message(b) is None


def test_closed_mid_body(pair):
    # заголовок обещает 10 байт, а приходит 3 и соединение закрывается
    a, b = pair
    a.sendall(struct.pack("!I", 10) + b"abc")
    a.close()
    with pytest.raises(ProtocolError) as e:
        recv_message(b)
    assert e.value.code == "BAD_REQUEST"


def test_ok_and_error():
    assert ok({"a": 1}) == {"status": "ok", "data": {"a": 1}}
    assert ok() == {"status": "ok", "data": {}}
    assert error("FORBIDDEN", "no") == {
        "status": "error", "code": "FORBIDDEN", "message": "no"
    }
