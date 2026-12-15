"""
Регистрация и вход пользователей

Пароли НИКОГДА не хранятся в базе в открытом виде
Хранится только хэш: hash = PBKDF2(пароль + pepper, соль)

salt (соль)  - случайные 16 байт, своя у каждого пользователя, лежит в базе
               одинаковые пароли дают разные хэши
pepper       - секретная строка из .env, одна на весь сервер, в базе её нет
               если украдут только базу, без pepper хэши подобрать нельзя
PBKDF2       - медленная функция хэширования (600 000 повторов SHA-256, рекомендация OWASP),
               чтобы перебор паролей занимал очень много времени
"""

import hashlib
import hmac
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

HASH_ITERATIONS = 600_000
SALT_SIZE = 16

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 5

# имя: только латинские буквы, цифры и _, длина от 3 до 20
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,20}$")
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 64


class AuthError(Exception):
    """Ошибка входа или регистрации, code уйдёт клиенту в ответе сервера"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def now_utc():
    """Текущее время в UTC, чтобы не зависеть от часового пояса компьютера"""
    return datetime.now(timezone.utc)


class AuthManager:

    def __init__(self, db, pepper):
        if not pepper:
            # без pepper сервер запускать нельзя: защита была бы слабее, чем заявлено
            raise ValueError("PEPPER is not set in .env")
        self.db = db
        self.pepper = pepper
        # хэш-пустышка для несуществующих пользователей (объяснение в login)
        self.dummy_salt = os.urandom(SALT_SIZE)

    def hash_password(self, password, salt):
        """Возвращает 32 байта хэша"""
        return hashlib.pbkdf2_hmac(
            "sha256",
            (password + self.pepper).encode("utf-8"),
            salt,
            HASH_ITERATIONS,
        )

    def _validate(self, username, password):
        """Проверяет формат имени и пароля, при ошибке бросает AuthError"""
        if not isinstance(username, str) or not USERNAME_PATTERN.match(username):
            raise AuthError(
                "BAD_REQUEST",
                "Username: 3-20 characters, only English letters, digits and _",
            )
        if not isinstance(password, str) or not (
            MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
        ):
            raise AuthError(
                "BAD_REQUEST",
                f"Password: {MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH} characters",
            )

    def _create(self, username, password, role):
        """Общий код для регистрации ученика и создания учителя"""
        self._validate(username, password)
        # новая случайная соль для каждого пользователя
        salt = os.urandom(SALT_SIZE)
        pw_hash = self.hash_password(password, salt)
        try:
            return self.db.create_user(username, pw_hash, salt, role)
        except sqlite3.IntegrityError:
            # UNIQUE в базе не дал создать второго пользователя с тем же именем
            raise AuthError("USERNAME_TAKEN", "This username is already taken")

    def register(self, username, password):
        """Регистрация доступна только для учеников"""
        return self._create(username, password, "student")

    def create_teacher(self, username, password):
        """Вызывается только из кода сервера (seed), не по команде клиента"""
        return self._create(username, password, "teacher")

    def login(self, username, password, ip):
        """
        Проверяет имя и пароль
        Успех: возвращает {"id", "username", "role"}
        Ошибка: бросает AuthError с кодом AUTH_FAILED или ACCOUNT_LOCKED
        """
        if not isinstance(username, str) or not isinstance(password, str):
            raise AuthError("BAD_REQUEST", "Username and password must be text")

        user = self.db.get_user_by_username(username)

        if user is None:
            # всё равно считаем хэш, чтобы ответ шёл столько же времени,
            # сколько для существующего пользователя: по времени ответа
            # нельзя угадать, есть ли такой логин
            self.hash_password(password, self.dummy_salt)
            self.db.log_login(username, ip, False)
            raise AuthError("AUTH_FAILED", "Wrong username or password")

        # аккаунт заблокирован? пароль даже не проверяем
        if user["locked_until"] is not None:
            locked_until = datetime.fromisoformat(user["locked_until"])
            if now_utc() < locked_until:
                self.db.log_login(username, ip, False)
                raise AuthError(
                    "ACCOUNT_LOCKED",
                    f"Too many failed attempts, try again in {LOCK_MINUTES} minutes",
                )

        pw_hash = self.hash_password(password, user["salt"])

        # compare_digest сравнивает за одинаковое время,
        # обычное == останавливается на первом несовпавшем байте
        if not hmac.compare_digest(pw_hash, user["pw_hash"]):
            failed = user["failed_attempts"] + 1
            locked_until = None
            if failed >= MAX_FAILED_ATTEMPTS:
                # блокируем и обнуляем счётчик: после блокировки снова 5 попыток
                locked_until = (now_utc() + timedelta(minutes=LOCK_MINUTES)).isoformat()
                failed = 0
            self.db.update_login_state(user["id"], failed, locked_until)
            self.db.log_login(username, ip, False)
            raise AuthError("AUTH_FAILED", "Wrong username or password")

        # успешный вход: сбрасываем счётчик и блокировку
        self.db.update_login_state(user["id"], 0, None)
        self.db.log_login(username, ip, True)
        return {"id": user["id"], "username": user["username"], "role": user["role"]}
