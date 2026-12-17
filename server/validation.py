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
QUESTION_MAX = 1000
ANSWER_MAX = 1000
OPTION_MAX = 200

MIN_OPTIONS = 2
MAX_OPTIONS = 4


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


def get_options(data, key):
    """Достаёт список вариантов ответа: от 2 до 4 непустых строк"""
    value = data.get(key)
    if not isinstance(value, list) or not (MIN_OPTIONS <= len(value) <= MAX_OPTIONS):
        raise RequestError(
            "BAD_REQUEST", f"Field '{key}' must be a list of {MIN_OPTIONS}-{MAX_OPTIONS} options"
        )
    for option in value:
        if not isinstance(option, str) or option.strip() == "" or len(option) > OPTION_MAX:
            raise RequestError(
                "BAD_REQUEST", f"Every option must be text of 1-{OPTION_MAX} characters"
            )
    return value


def get_question_fields(data, kind):
    """
    Проверяет текст, варианты и правильный ответ вопроса
    choice: варианты обязательны, правильный ответ должен быть одним из них
    open:   вариантов нет, правильный ответ это эталон для проверки
    """
    text = get_str(data, "text", QUESTION_MAX)
    if kind == "choice":
        options = get_options(data, "options")
        correct = get_str(data, "correct_answer", OPTION_MAX)
        if correct not in options:
            raise RequestError("BAD_REQUEST", "Correct answer must be one of the options")
    elif kind == "open":
        options = None
        correct = get_str(data, "correct_answer", ANSWER_MAX)
    else:
        raise RequestError("BAD_REQUEST", "Question kind must be 'choice' or 'open'")
    return text, options, correct
