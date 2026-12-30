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
    video_url   TEXT NOT NULL DEFAULT '',
    order_num   INTEGER NOT NULL,
    created_by  INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id    INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    title        TEXT NOT NULL,
    statement    TEXT NOT NULL,
    starter_code TEXT NOT NULL DEFAULT '',
    order_num    INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS task_tests (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    input           TEXT NOT NULL,
    expected_output TEXT NOT NULL,
    is_hidden       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS submissions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id),
    task_id         INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    code            TEXT NOT NULL,
    code_hash       TEXT NOT NULL,
    passed          INTEGER NOT NULL,
    total           INTEGER NOT NULL,
    results_json    TEXT NOT NULL,
    ai_feedback     TEXT,
    teacher_comment TEXT,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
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

    def create_lesson(self, title, topic, content, order_num, created_by, video_url=""):
        new_id, _ = self._write(
            "INSERT INTO lessons (title, topic, content, video_url, order_num, created_by) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (title, topic, content, video_url, order_num, created_by),
        )
        return new_id

    def list_lessons(self):
        # без content: для списка уроков текст не нужен, меньше данных по сети
        # task_count: сколько задач в уроке, считает подзапрос
        return self._fetch_all(
            "SELECT id, title, topic, video_url, order_num, "
            "(SELECT COUNT(*) FROM tasks WHERE tasks.lesson_id = lessons.id) AS task_count "
            "FROM lessons ORDER BY order_num, id"
        )

    def get_lesson(self, lesson_id):
        return self._fetch_one("SELECT * FROM lessons WHERE id = ?", (lesson_id,))

    def update_lesson(self, lesson_id, title, topic, content, order_num, video_url=""):
        """Возвращает True, если урок был найден и изменён"""
        _, changed = self._write(
            "UPDATE lessons SET title = ?, topic = ?, content = ?, video_url = ?, order_num = ? "
            "WHERE id = ?",
            (title, topic, content, video_url, order_num, lesson_id),
        )
        return changed > 0

    def delete_lesson(self, lesson_id):
        """Задачи, тесты и сдачи урока удаляются автоматически (ON DELETE CASCADE)"""
        _, changed = self._write("DELETE FROM lessons WHERE id = ?", (lesson_id,))
        return changed > 0

    # ---------- задачи и тесты ----------

    def save_task(self, task_id, lesson_id, title, statement, starter_code, order_num, tests):
        """
        task_id = None: создать новую задачу, иначе изменить существующую
        tests: список {"input", "expected_output", "is_hidden"}, старые тесты заменяются
        Возвращает id задачи или None, если задачи с таким id нет
        Всё делается в одной транзакции: либо задача и тесты сохранятся целиком, либо ничего
        """
        with self.lock:
            conn = self._connect()
            try:
                if task_id is None:
                    cursor = conn.execute(
                        "INSERT INTO tasks (lesson_id, title, statement, starter_code, order_num) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (lesson_id, title, statement, starter_code, order_num),
                    )
                    task_id = cursor.lastrowid
                else:
                    cursor = conn.execute(
                        "UPDATE tasks SET title = ?, statement = ?, starter_code = ?, order_num = ? "
                        "WHERE id = ?",
                        (title, statement, starter_code, order_num, task_id),
                    )
                    if cursor.rowcount == 0:
                        return None
                    conn.execute("DELETE FROM task_tests WHERE task_id = ?", (task_id,))

                for test in tests:
                    conn.execute(
                        "INSERT INTO task_tests (task_id, input, expected_output, is_hidden) "
                        "VALUES (?, ?, ?, ?)",
                        (task_id, test["input"], test["expected_output"], int(test["is_hidden"])),
                    )
                # commit только в конце: при ошибке выше изменения не сохранятся
                conn.commit()
                return task_id
            finally:
                conn.close()

    def get_task(self, task_id):
        return self._fetch_one(
            "SELECT id, lesson_id, title, statement, starter_code, order_num FROM tasks WHERE id = ?",
            (task_id,),
        )

    def list_tasks(self, lesson_id):
        return self._fetch_all(
            "SELECT id, lesson_id, title, statement, starter_code, order_num FROM tasks "
            "WHERE lesson_id = ? ORDER BY order_num, id",
            (lesson_id,),
        )

    def delete_task(self, task_id):
        """Тесты и сдачи задачи удаляются автоматически (ON DELETE CASCADE)"""
        _, changed = self._write("DELETE FROM tasks WHERE id = ?", (task_id,))
        return changed > 0

    def get_tests(self, task_id):
        rows = self._fetch_all(
            "SELECT id, input, expected_output, is_hidden FROM task_tests WHERE task_id = ? ORDER BY id",
            (task_id,),
        )
        # в SQLite нет bool, там 0/1: превращаем обратно в True/False
        for row in rows:
            row["is_hidden"] = bool(row["is_hidden"])
        return rows

    # ---------- сдачи ----------

    def save_submission(self, user_id, task_id, code, code_hash, passed, total, results):
        """results: список результатов тестов, в базе хранится как JSON-текст"""
        new_id, _ = self._write(
            "INSERT INTO submissions (user_id, task_id, code, code_hash, passed, total, results_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, task_id, code, code_hash, passed, total, json.dumps(results, ensure_ascii=False)),
        )
        return new_id

    def get_submission(self, submission_id):
        """Сдача вместе с именем ученика и названием задачи (JOIN), или None"""
        row = self._fetch_one(
            "SELECT s.*, u.username, t.title AS task_title, t.lesson_id "
            "FROM submissions s "
            "JOIN users u ON u.id = s.user_id "
            "JOIN tasks t ON t.id = s.task_id "
            "WHERE s.id = ?",
            (submission_id,),
        )
        if row is None:
            return None
        # JSON-текст из базы превращаем обратно в список и словарь
        row["results"] = json.loads(row.pop("results_json"))
        row["ai_feedback"] = json.loads(row["ai_feedback"]) if row["ai_feedback"] else None
        return row

    def set_ai_feedback(self, submission_id, feedback):
        """Возвращает False, если сдачи уже нет (например, учитель удалил задачу)"""
        _, changed = self._write(
            "UPDATE submissions SET ai_feedback = ? WHERE id = ?",
            (json.dumps(feedback, ensure_ascii=False), submission_id),
        )
        return changed > 0

    def set_teacher_comment(self, submission_id, comment):
        _, changed = self._write(
            "UPDATE submissions SET teacher_comment = ? WHERE id = ?",
            (comment, submission_id),
        )
        return changed > 0

    def find_feedback(self, task_id, code_hash):
        """
        Отзыв AI на точно такой же код в этой задаче, если он уже был
        Так одинаковая сдача не тратит повторный запрос к API
        """
        row = self._fetch_one(
            "SELECT ai_feedback FROM submissions "
            "WHERE task_id = ? AND code_hash = ? AND ai_feedback IS NOT NULL "
            "ORDER BY id DESC LIMIT 1",
            (task_id, code_hash),
        )
        if row is None:
            return None
        return json.loads(row["ai_feedback"])

    def list_best_results(self, user_id=None):
        """
        Лучший результат по каждой паре (ученик, задача)
        user_id задан: только один ученик (экран "Мой прогресс")
        user_id = None: все ученики (экран учителя)
        GROUP BY собирает все сдачи пары в одну строку, MAX и COUNT считают по ним
        """
        sql = (
            "SELECT s.user_id, u.username, s.task_id, t.title AS task_title, t.lesson_id, "
            "l.title AS lesson_title, "
            "MAX(s.passed) AS best_passed, MAX(s.total) AS total, "
            "COUNT(*) AS attempts, MAX(s.id) AS last_submission_id "
            "FROM submissions s "
            "JOIN users u ON u.id = s.user_id "
            "JOIN tasks t ON t.id = s.task_id "
            "JOIN lessons l ON l.id = t.lesson_id "
        )
        group = "GROUP BY s.user_id, s.task_id ORDER BY u.username, l.order_num, t.order_num, t.id"
        if user_id is None:
            return self._fetch_all(sql + group)
        return self._fetch_all(sql + "WHERE s.user_id = ? " + group, (user_id,))
