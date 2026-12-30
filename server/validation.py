"""
Проверка данных, которые прислал клиент

Правило безопасности: сервер НЕ доверяет клиенту
Клиента можно подменить или изменить, поэтому каждое поле
проверяется на сервере: есть ли оно, правильный ли тип, нормальная ли длина
"""

# максимальные длины текстовых полей
TITLE_MAX = 100
TOPIC_MAX = 50
CONTENT_MAX = 20000
STATEMENT_MAX = 5000
CODE_MAX = 10 * 1024       # код ученика и заготовка задачи
TEST_IO_MAX = 4 * 1024     # вход и ожидаемый вывод одного теста
COMMENT_MAX = 1000
URL_MAX = 300

TESTS_MIN = 1
TESTS_MAX = 20


class RequestError(Exception):
    """Ошибка в запросе клиента, code уйдёт клиенту в ответе"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def get_str(data, key, max_len):
    """Достаёт обязательное непустое текстовое поле"""
    value = data.get(key)
    if not isinstance(value, str):
        raise RequestError("BAD_REQUEST", f"Field '{key}' must be text")
    if value.strip() == "":
        raise RequestError("BAD_REQUEST", f"Field '{key}' is empty")
    if len(value) > max_len:
        raise RequestError("BAD_REQUEST", f"Field '{key}' is longer than {max_len} characters")
    return value


def get_int(data, key):
    """Достаёт обязательное целое число"""
    value = data.get(key)
    # в Python True и False тоже считаются int (True == 1), их отсекаем отдельно
    if isinstance(value, bool) or not isinstance(value, int):
        raise RequestError("BAD_REQUEST", f"Field '{key}' must be a whole number")
    return value


def get_text(data, key, max_len):
    """Как get_str, но пустая строка разрешена (код, вход теста, комментарий)"""
    value = data.get(key)
    if not isinstance(value, str):
        raise RequestError("BAD_REQUEST", f"Field '{key}' must be text")
    if len(value) > max_len:
        raise RequestError("BAD_REQUEST", f"Field '{key}' is longer than {max_len} characters")
    return value


def get_code(data, key="code"):
    return get_text(data, key, CODE_MAX)


def get_video_url(data):
    """
    Ссылка на видео: пусто или https://...
    Клиент откроет её в браузере, поэтому другие схемы (file://, javascript:)
    сервер не принимает вообще
    """
    value = data.get("video_url", "")
    if not isinstance(value, str) or len(value) > URL_MAX:
        raise RequestError("BAD_REQUEST", "Field 'video_url' must be text up to 300 characters")
    if value != "" and not value.startswith("https://"):
        raise RequestError("BAD_REQUEST", "Video link must start with https://")
    return value


def get_tests(data):
    """
    Тесты задачи: список от 1 до 20 словарей {"input", "expected_output", "is_hidden"}
    Возвращает новый список только с этими тремя полями
    """
    value = data.get("tests")
    if not isinstance(value, list) or not (TESTS_MIN <= len(value) <= TESTS_MAX):
        raise RequestError("BAD_REQUEST", f"A task needs {TESTS_MIN}-{TESTS_MAX} tests")

    tests = []
    for test in value:
        if not isinstance(test, dict):
            raise RequestError("BAD_REQUEST", "Every test must be an object")
        if not isinstance(test.get("is_hidden"), bool):
            raise RequestError("BAD_REQUEST", "Field 'is_hidden' must be true or false")
        tests.append({
            "input": get_text(test, "input", TEST_IO_MAX),
            "expected_output": get_text(test, "expected_output", TEST_IO_MAX),
            "is_hidden": test["is_hidden"],
        })
    return tests
