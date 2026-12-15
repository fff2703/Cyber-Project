"""
Сессии пользователей

После успешного входа сервер выдаёт клиенту токен: длинную случайную строку
Клиент прикладывает токен к каждому запросу, по нему сервер понимает,
кто отправил запрос, и не спрашивает пароль каждый раз

Правило: у пользователя может быть только одна активная сессия
Новый вход (например, с другого компьютера) отменяет старый токен
"""

import secrets
import threading


class SessionManager:

    def __init__(self):
        # токен -> данные пользователя {"id", "username", "role"}
        self.users_by_token = {}
        # id пользователя -> его текущий токен (чтобы найти старую сессию)
        self.token_by_user_id = {}
        # словари меняются из разных потоков, замок защищает их
        self.lock = threading.Lock()

    def create(self, user):
        """Создаёт новую сессию и отменяет предыдущую сессию этого пользователя"""
        # secrets, а не random: random предсказуем, secrets криптостойкий
        # token_hex(32) = 32 случайных байта = 64 шестнадцатеричных символа
        token = secrets.token_hex(32)
        with self.lock:
            old_token = self.token_by_user_id.get(user["id"])
            if old_token is not None:
                del self.users_by_token[old_token]
            self.users_by_token[token] = user
            self.token_by_user_id[user["id"]] = token
        return token

    def get(self, token):
        """Возвращает пользователя по токену или None, если токен недействителен"""
        if not isinstance(token, str):
            return None
        with self.lock:
            return self.users_by_token.get(token)

    def remove(self, token):
        """Выход из системы: токен перестаёт работать"""
        with self.lock:
            # pop с None не бросает ошибку, если токена уже нет
            user = self.users_by_token.pop(token, None)
            if user is not None:
                self.token_by_user_id.pop(user["id"], None)
