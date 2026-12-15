"""
Работа с базой данных SQLite

Все SQL-запросы проекта находятся только в этом файле
Правило: значения ВСЕГДА передаются через "?" (параметризованные запросы),
никогда не вставляются в строку SQL через f-строки или +
Так SQL Injection невозможен: база получает значение отдельно от команды
"""

import json
import sqlite3
import threading


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT NOT NULL UNIQUE,
    pw_hash         BLOB NOT NULL,
    salt            BLOB NOT NULL,
    role            TEXT NOT NULL CHECK (role IN ('student', 'teacher')),
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    TEXT,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lessons (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    topic       TEXT NOT NULL,
    content     TEXT NOT NULL,
    order_num   INTEGER NOT NULL,
    created_by  INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS questions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id       INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    kind            TEXT NOT NULL CHECK (kind IN ('choice', 'open')),
    text            TEXT NOT NULL,
    options_json    TEXT,
    correct_answer  TEXT
);

CREATE TABLE IF NOT EXISTS attempts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    lesson_id   INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    score       INTEGER NOT NULL,
    total       INTEGER NOT NULL,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS open_answers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id  INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    answer      TEXT NOT NULL,
    ai_score    INTEGER,
    ai_feedback TEXT
);

CREATE TABLE IF NOT EXISTS login_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username    TEXT NOT NULL,
    ip          TEXT NOT NULL,
    success     INTEGER NOT NULL,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class Database:
    """Класс-обёртка над SQLite: каждый метод это одна операция с данными"""

    def __init__(self, path):
        self.path = path
        # сервер многопоточный: замок не даёт двум потокам писать одновременно
        self.lock = threading.Lock()

    # ---------- служебные методы ----------

    def _connect(self):
        """Открывает новое соединение с базой"""
        # отдельное соединение на каждый запрос: так безопасно работать из разных потоков
        conn = sqlite3.connect(self.path)
        # строки результата можно читать по имени колонки: row["title"]
        conn.row_factory = sqlite3.Row
        # в SQLite внешние ключи по умолчанию выключены, включаем
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _write(self, sql, params=()):
        """
        Выполняет INSERT / UPDATE / DELETE
        Возвращает (id новой строки, сколько строк изменено)
        """
        with self.lock:
            conn = self._connect()
            try:
                cursor = conn.execute(sql, params)
                conn.commit()
                return cursor.lastrowid, cursor.rowcount
            finally:
                # finally выполняется всегда, даже при ошибке: соединение не утечёт
                conn.close()

    def _fetch_one(self, sql, params=()):
        """SELECT одной строки, возвращает словарь или None"""
        conn = self._connect()
        try:
            row = conn.execute(sql, params).fetchone()
            if row is None:
                return None
            return dict(row)
        finally:
            conn.close()

    def _fetch_all(self, sql, params=()):
        """SELECT многих строк, возвращает список словарей"""
        conn = self._connect()
        try:
            rows = conn.execute(sql, params).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def init_schema(self):
        """Создаёт таблицы, если их ещё нет"""
        with self.lock:
            conn = self._connect()
            try:
                conn.executescript(SCHEMA)
                conn.commit()
            finally:
                conn.close()

    # ---------- пользователи ----------

    def create_user(self, username, pw_hash, salt, role):
        """Создаёт пользователя, при занятом имени бросает sqlite3.IntegrityError"""
        new_id, _ = self._write(
            "INSERT INTO users (username, pw_hash, salt, role) VALUES (?, ?, ?, ?)",
            (username, pw_hash, salt, role),
        )
        return new_id

    def get_user_by_username(self, username):
        return self._fetch_one("SELECT * FROM users WHERE username = ?", (username,))

    def update_login_state(self, user_id, failed_attempts, locked_until):
        """Сохраняет счётчик неудачных входов и время блокировки"""
        self._write(
            "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?",
            (failed_attempts, locked_until, user_id),
        )

    def log_login(self, username, ip, success):
        # bool превращаем в 0/1, в SQLite нет отдельного типа для True/False
        self._write(
            "INSERT INTO login_log (username, ip, success) VALUES (?, ?, ?)",
            (username, ip, int(success)),
        )

    def list_login_log(self):
        return self._fetch_all("SELECT * FROM login_log ORDER BY id")

    # ---------- уроки ----------

    def create_lesson(self, title, topic, content, order_num, created_by):
        new_id, _ = self._write(
            "INSERT INTO lessons (title, topic, content, order_num, created_by) "
            "VALUES (?, ?, ?, ?, ?)",
            (title, topic, content, order_num, created_by),
        )
        return new_id

    def list_lessons(self):
        # без content: для списка уроков текст не нужен, меньше данных по сети
        return self._fetch_all(
            "SELECT id, title, topic, order_num FROM lessons ORDER BY order_num, id"
        )

    def get_lesson(self, lesson_id):
        return self._fetch_one("SELECT * FROM lessons WHERE id = ?", (lesson_id,))

    def update_lesson(self, lesson_id, title, topic, content, order_num):
        """Возвращает True, если урок был найден и изменён"""
        _, changed = self._write(
            "UPDATE lessons SET title = ?, topic = ?, content = ?, order_num = ? WHERE id = ?",
            (title, topic, content, order_num, lesson_id),
        )
        return changed > 0

    def delete_lesson(self, lesson_id):
        """Вопросы и попытки урока удаляются автоматически (ON DELETE CASCADE)"""
        _, changed = self._write("DELETE FROM lessons WHERE id = ?", (lesson_id,))
        return changed > 0

    # ---------- вопросы ----------

    def create_question(self, lesson_id, kind, text, options, correct_answer):
        """
        kind: 'choice' (выбор из вариантов) или 'open' (открытый ответ)
        options: список строк или None, хранится в базе как JSON-текст
        """
        options_json = json.dumps(options, ensure_ascii=False) if options is not None else None
        new_id, _ = self._write(
            "INSERT INTO questions (lesson_id, kind, text, options_json, correct_answer) "
            "VALUES (?, ?, ?, ?, ?)",
            (lesson_id, kind, text, options_json, correct_answer),
        )
        return new_id

    def get_question(self, question_id):
        row = self._fetch_one("SELECT * FROM questions WHERE id = ?", (question_id,))
        if row is None:
            return None
        return self._question_from_row(row, include_answers=True)

    def get_questions(self, lesson_id, include_answers):
        """
        include_answers=False для учеников: правильный ответ не уходит клиенту,
        иначе его можно было бы подсмотреть в сетевом трафике
        """
        rows = self._fetch_all(
            "SELECT * FROM questions WHERE lesson_id = ? ORDER BY id", (lesson_id,)
        )
        return [self._question_from_row(row, include_answers) for row in rows]

    def _question_from_row(self, row, include_answers):
        """Превращает строку из базы в удобный словарь"""
        question = {
            "id": row["id"],
            "lesson_id": row["lesson_id"],
            "kind": row["kind"],
            "text": row["text"],
            "options": json.loads(row["options_json"]) if row["options_json"] else None,
        }
        if include_answers:
            question["correct_answer"] = row["correct_answer"]
        return question

    def update_question(self, question_id, text, options, correct_answer):
        options_json = json.dumps(options, ensure_ascii=False) if options is not None else None
        _, changed = self._write(
            "UPDATE questions SET text = ?, options_json = ?, correct_answer = ? WHERE id = ?",
            (text, options_json, correct_answer, question_id),
        )
        return changed > 0

    def delete_question(self, question_id):
        _, changed = self._write("DELETE FROM questions WHERE id = ?", (question_id,))
        return changed > 0

    # ---------- попытки и ответы ----------

    def save_attempt(self, user_id, lesson_id, score, total):
        new_id, _ = self._write(
            "INSERT INTO attempts (user_id, lesson_id, score, total) VALUES (?, ?, ?, ?)",
            (user_id, lesson_id, score, total),
        )
        return new_id

    def save_open_answer(self, attempt_id, question_id, answer, ai_score=None, ai_feedback=None):
        new_id, _ = self._write(
            "INSERT INTO open_answers (attempt_id, question_id, answer, ai_score, ai_feedback) "
            "VALUES (?, ?, ?, ?, ?)",
            (attempt_id, question_id, answer, ai_score, ai_feedback),
        )
        return new_id

    def list_attempts(self, user_id=None):
        """
        user_id задан: попытки одного ученика (экран "Мой прогресс")
        user_id = None: попытки всех учеников (экран учителя)
        JOIN подтягивает имя ученика и название урока из других таблиц
        """
        sql = (
            "SELECT a.id, a.user_id, u.username, a.lesson_id, l.title AS lesson_title, "
            "a.score, a.total, a.created_at "
            "FROM attempts a "
            "JOIN users u ON u.id = a.user_id "
            "JOIN lessons l ON l.id = a.lesson_id "
        )
        if user_id is None:
            return self._fetch_all(sql + "ORDER BY a.id")
        return self._fetch_all(sql + "WHERE a.user_id = ? ORDER BY a.id", (user_id,))
