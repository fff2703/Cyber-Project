# WebShield Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Клиент-серверная обучающая платформа по веб-безопасности: TLS-сокет-сервер с потоками, свой протокол, SQLite3, GUI на CustomTkinter, роли ученик/учитель, AI-тьютор как бонус.

**Architecture:** Сервер принимает TLS-соединения и запускает `ClientHandler` в отдельном потоке на каждого клиента. Сообщения: 4 байта длины + JSON. Логика разделена на `Database`, `AuthManager`, `SessionManager`; клиент общается через `ServerConnection` и показывает экраны в `App`.

**Tech Stack:** Python 3.10+, `socket`, `ssl`, `threading`, `sqlite3`, `hashlib`, `secrets`, `customtkinter`, `python-dotenv`, `cryptography` (только `tools/gen_cert.py`), `pytest`.

**Spec:** `docs/superpowers/specs/2026-12-14-webshield-platform-design.md`

## Global Constraints

- Сообщение: `struct.pack("!I", len(body)) + body`, body = UTF-8 JSON.
- `MAX_MESSAGE_SIZE = 64 * 1024`; больше: ошибка `MSG_TOO_LARGE`, соединение закрывается.
- Таймаут сокета клиента на сервере: 300 с.
- Хэш: `hashlib.pbkdf2_hmac("sha256", (password + PEPPER).encode(), salt, 600_000)`, `salt = os.urandom(16)`.
- Блокировка: 5 неудачных входов подряд -> `locked_until = now + 5 min`.
- Токен: `secrets.token_hex(32)`, только в памяти сервера, одна активная сессия на пользователя.
- TLS: `ssl.PROTOCOL_TLS_SERVER`, `minimum_version = TLSVersion.TLSv1_2`; клиент `check_hostname=True`, `load_verify_locations("certs/server.crt")`, hostname `localhost` в SAN сертификата.
- Все SQL только с `?`-параметрами. Никаких f-строк в SQL.
- Секреты (`PEPPER`, `ADMIN_PASSWORD`, `LLM_API_KEY`) только в `.env`; `.env`, `certs/`, `*.db`, `logs/` в `.gitignore`.
- Роли: `student`, `teacher`. Регистрация создаёт только `student`.
- Ответ: `{"status": "ok", "data": {...}}` или `{"status": "error", "code": CODE, "message": str}`.
- Коды ошибок: `BAD_REQUEST`, `UNKNOWN_CMD`, `MSG_TOO_LARGE`, `AUTH_FAILED`, `ACCOUNT_LOCKED`, `USERNAME_TAKEN`, `SESSION_EXPIRED`, `FORBIDDEN`, `NOT_FOUND`, `SERVER_ERROR`.
- Комментарии в коде короткие, без точки в конце.

## Review Focus

1. Сообщение приходит по частям (TCP режет поток) -> `recv_message` собирает его целиком. Тест в Task 1.
2. Клиент обрывает соединение посреди сообщения -> поток клиента завершается, сервер продолжает обслуживать других. Тест в Task 6.
3. Логин с SQL-подобной строкой (`' OR 1=1 --`) -> обычный `AUTH_FAILED`, в БД нет изменений. Тест в Task 3.
4. Тот же пользователь входит со второго клиента -> старый токен даёт `SESSION_EXPIRED`. Тест в Task 4.
5. Ученик отправляет команду учителя -> `FORBIDDEN`, данные не меняются. Тест в Task 6.

---

### Task 1: Каркас проекта, конфиг и протокол

**Files:**
- Create: `requirements.txt`, `.gitignore`, `.env.example`, `common/__init__.py`, `common/config.py`, `common/protocol.py`
- Test: `tests/test_protocol.py`

**Interfaces:**
- Produces:
  - `common.config.Config` (обычный класс, все значения читаются в `__init__`, создаётся как `Config()`): `host: str`, `port: int`, `db_path: str`, `pepper: str`, `cert_file: str`, `key_file: str`, `admin_username: str`, `admin_password: str`, `llm_api_key: str | None` (через `python-dotenv`, дефолты `127.0.0.1`, `5555`, `webshield.db`, `certs/server.crt`, `certs/server.key`)
  - `common.protocol.MAX_MESSAGE_SIZE: int`
  - `class ProtocolError(Exception)` с атрибутом `code: str`
  - `send_message(sock, obj: dict) -> None`
  - `recv_message(sock) -> dict | None` (None, если соединение закрыто до заголовка)
  - `recv_exact(sock, n: int) -> bytes | None`
  - `ok(data: dict | None = None) -> dict`, `error(code: str, message: str) -> dict`

- [ ] **Step 1: Написать `requirements.txt`** (`customtkinter`, `python-dotenv`, `cryptography`, `pytest`), `.gitignore` (`.env`, `certs/`, `*.db`, `logs/`, `__pycache__/`), `.env.example` со всеми ключами `Config` и пустыми значениями.

- [ ] **Step 2: Написать падающие тесты** (через `socket.socketpair()`)

```python
def test_roundtrip(): send_message(a, {"cmd": "ping"}); assert recv_message(b) == {"cmd": "ping"}
def test_fragmented():  # заголовок и тело отправлены по 1 байту
    assert recv_message(b) == {"x": "привет"}
def test_too_large_header():  # заголовок с длиной MAX_MESSAGE_SIZE + 1
    with pytest.raises(ProtocolError) as e: recv_message(b)
    assert e.value.code == "MSG_TOO_LARGE"
def test_bad_json(): ...  # ProtocolError с code == "BAD_REQUEST"
def test_closed_returns_none(): a.close(); assert recv_message(b) is None
def test_closed_mid_body():  # заголовок 10, тело 3 байта, close -> ProtocolError BAD_REQUEST
```

- [ ] **Step 3: Запустить** `pytest tests/test_protocol.py -v` -> FAIL (ImportError)

- [ ] **Step 4: Реализовать `common/protocol.py` и `common/config.py`.** `recv_exact` крутит `sock.recv(n - len(buf))` до полного размера. `recv_message` проверяет длину до чтения тела. Тело, которое не JSON-объект (`dict`), тоже `BAD_REQUEST`.

- [ ] **Step 5: Запустить** `pytest tests/test_protocol.py -v` -> PASS

- [ ] **Step 6: Commit** `git add -A && git commit -m "Add project skeleton, config and message protocol"`

---

### Task 2: База данных

**Files:**
- Create: `server/__init__.py`, `server/database.py`
- Test: `tests/test_database.py`

**Interfaces:**
- Produces `class Database(path: str)`:
  - `init_schema() -> None` (схема из раздела 9 спецификации, `PRAGMA foreign_keys = ON`)
  - users: `create_user(username, pw_hash: bytes, salt: bytes, role) -> int` (`sqlite3.IntegrityError` при дубле), `get_user_by_username(username) -> dict | None`, `update_login_state(user_id, failed_attempts: int, locked_until: str | None)`, `log_login(username, ip, success: bool)`, `list_login_log() -> list[dict]`
  - lessons: `create_lesson(title, topic, content, order_num, created_by) -> int`, `list_lessons() -> list[dict]`, `get_lesson(id) -> dict | None`, `update_lesson(id, title, topic, content, order_num) -> bool`, `delete_lesson(id) -> bool`
  - questions: `create_question(lesson_id, kind, text, options: list[str] | None, correct_answer: str | None) -> int`, `get_question(id) -> dict | None` (с ответом), `get_questions(lesson_id, include_answers: bool) -> list[dict]`, `update_question(id, text, options, correct_answer) -> bool`, `delete_question(id) -> bool`
  - attempts: `save_attempt(user_id, lesson_id, score, total) -> int`, `save_open_answer(attempt_id, question_id, answer, ai_score=None, ai_feedback=None) -> int`, `list_attempts(user_id: int | None = None) -> list[dict]` (с `username` и `lesson title`)
- Каждый метод открывает своё соединение (`sqlite3.connect(path)`, `row_factory = sqlite3.Row`); запись под `threading.Lock`.

- [ ] **Step 1: Падающие тесты** (БД в `tmp_path`):
  - `test_user_crud`, `test_duplicate_username_raises`
  - `test_lesson_crud` (create -> get -> update -> list -> delete -> get is None)
  - `test_delete_lesson_cascades_questions`
  - `test_questions_hide_answers`: `get_questions(lid, include_answers=False)` не содержит ключа `correct_answer`
  - `test_injection_string_stored_literally`: `create_lesson("'); DROP TABLE users; --", ...)`, после этого `get_user_by_username` работает, заголовок сохранён как есть
- [ ] **Step 2: Запустить** `pytest tests/test_database.py -v` -> FAIL
- [ ] **Step 3: Реализовать `Database`** (`options` хранится как `json.dumps`)
- [ ] **Step 4: Запустить** -> PASS
- [ ] **Step 5: Commit** `"Add SQLite database layer"`

---

### Task 3: AuthManager

**Files:**
- Create: `server/auth.py`
- Test: `tests/test_auth.py`

**Interfaces:**
- Consumes: `Database` (Task 2)
- Produces `class AuthManager(db: Database, pepper: str)`:
  - `hash_password(password, salt: bytes) -> bytes`
  - `register(username, password) -> int`; валидация: username `^[A-Za-z0-9_]{3,20}$`, пароль 8–64 символа, иначе `AuthError("BAD_REQUEST")`; дубль -> `AuthError("USERNAME_TAKEN")`; пустой pepper -> `ValueError` в конструкторе
  - `create_teacher(username, password) -> int`
  - `login(username, password, ip) -> dict` (`{"id", "username", "role"}`), иначе `AuthError(code)` с `AUTH_FAILED` или `ACCOUNT_LOCKED`
- Сравнение хэшей через `hmac.compare_digest`. Несуществующий пользователь тоже `AUTH_FAILED` (не раскрываем, существует ли логин).

- [ ] **Step 1: Падающие тесты:**
  - `test_register_and_login`
  - `test_wrong_password` -> `AUTH_FAILED`
  - `test_same_password_different_hash` (разная соль у двух пользователей)
  - `test_lock_after_5_failures`: 5 неверных, затем верный пароль -> `ACCOUNT_LOCKED`; после подмены `locked_until` на прошлое вход проходит
  - `test_injection_login`: `login("' OR 1=1 --", "x", ip)` -> `AUTH_FAILED`
  - `test_register_validation` (короткий пароль, недопустимый username)
  - `test_login_logged`: после попытки в `login_log` есть строка
- [ ] **Step 2: Запустить** `pytest tests/test_auth.py -v` -> FAIL
- [ ] **Step 3: Реализовать** (`locked_until` в ISO-формате UTC, успешный вход обнуляет счётчик)
- [ ] **Step 4: Запустить** -> PASS
- [ ] **Step 5: Commit** `"Add authentication with salted peppered hashes and lockout"`

---

### Task 4: SessionManager

**Files:**
- Create: `server/sessions.py`
- Test: `tests/test_sessions.py`

**Interfaces:**
- Produces `class SessionManager()` (потокобезопасный, `threading.Lock`):
  - `create(user: dict) -> str` (аннулирует предыдущий токен этого `user["id"]`)
  - `get(token: str | None) -> dict | None`
  - `remove(token) -> None`

- [ ] **Step 1: Падающие тесты:** `test_create_and_get`, `test_second_login_invalidates_first`, `test_remove`, `test_get_none_token`, `test_concurrent_create` (10 потоков создают сессии разным пользователям, все 10 валидны)
- [ ] **Step 2: Запустить** -> FAIL
- [ ] **Step 3: Реализовать** два словаря: `token -> user`, `user_id -> token`
- [ ] **Step 4: Запустить** -> PASS
- [ ] **Step 5: Commit** `"Add single-session manager"`

---

### Task 5: Сертификат и TLS-сервер

**Files:**
- Create: `tools/gen_cert.py`, `server/server.py`, `server/main.py`, `server/seed.py`
- Test: `tests/test_server_tls.py`

**Interfaces:**
- Consumes: `Config`, `Database`, `AuthManager`, `SessionManager`
- Produces:
  - `tools/gen_cert.py`: самоподписанный RSA 2048, CN и SAN `localhost`, срок 365 дней, пишет `certs/server.crt` и `certs/server.key`
  - `class Server(config: Config, handler_factory)`: `start() -> None` (блокирующий accept-цикл), `start_in_thread() -> threading.Thread`, `stop() -> None`, `port: int` (реальный порт, нужно для `port=0` в тестах)
  - `server/seed.py`: `seed(db, auth, config) -> None` создаёт учителя из `.env` (без `ADMIN_PASSWORD` -> `ValueError`) и 3 стартовых урока (SQL Injection, XSS, Secure Password Storage), в каждом 2 вопроса `choice` и 1 `open`, если уроков ещё нет
  - TLS handshake выполняется в потоке клиента, а не в accept-цикле: молчащий клиент не блокирует остальных
  - `accept` с таймаутом 1 с, чтобы `stop()` и Ctrl+C срабатывали (в том числе в Windows)
  - `server/main.py` до Task 6 использует временный `TemporaryHandler`, который отвечает `UNKNOWN_CMD`
  - логирование в `logs/server.log` через `logging` (подключение, отключение, ошибки)

- [ ] **Step 1: Падающий тест** (фикстура генерирует сертификат в `tmp_path`):
  - `test_tls_handshake`: клиент с проверкой сертификата подключается и получает ответ на `{"cmd": "ping"}`
  - `test_plain_tcp_rejected`: обычный сокет без TLS отправляет байты, сервер закрывает соединение и продолжает работать (следующий TLS-клиент подключается)
- [ ] **Step 2: Запустить** -> FAIL
- [ ] **Step 3: Реализовать.** Каждый принятый сокет: `settimeout(300)`, затем `threading.Thread(target=handler.run, daemon=True)`. Ошибки handshake логируются и не останавливают accept-цикл. Временный handler в тесте отвечает `ok({"pong": True})`.
- [ ] **Step 4: Запустить** -> PASS
- [ ] **Step 5: Commit** `"Add TLS socket server with thread per client"`

---

### Task 6: ClientHandler и все команды

**Files:**
- Create: `server/client_handler.py`, `server/validation.py` (`RequestError`, `get_str`, `get_int`, `get_options`, `get_question_fields`, лимиты длин)
- Modify: `server/main.py` (подключить настоящий handler)
- Test: `tests/test_commands.py`

**Interfaces:**
- Consumes: всё из Tasks 1–5
- Produces `class ClientHandler(sock, addr, db, auth, sessions, ai_tutor=None)`:
  - `run() -> None`: цикл `recv_message` -> `dispatch` -> `send_message`; `ProtocolError` с `MSG_TOO_LARGE` закрывает соединение, остальные возвращают ошибку; любое другое исключение в команде -> подробности в лог, клиенту `SERVER_ERROR` без деталей, соединение продолжает работать
  - `dispatch(request: dict) -> dict`
  - таблица `COMMANDS = {cmd: (method, required_role)}`, `required_role` одно из `None` (без токена), `"any"`, `"student"`, `"teacher"`
- Команды и поля `data` (по разделу 8 спецификации):
  - `register {username, password}` -> `{user_id}`
  - `login {username, password}` -> `{token, role, username}`
  - `logout {}`
  - `list_lessons {}` -> `{lessons: [...]}` ; `get_lesson {lesson_id}` -> `{lesson}`
  - `get_quiz {lesson_id}` -> `{questions}` без ответов
  - `submit_quiz {lesson_id, answers: {question_id: answer}}` -> `{score, total, results: [{question_id, correct}]}`; `choice` сравнивается сервером, `open` сохраняется в `open_answers` (оценка AI позже)
  - `my_progress {}` -> `{attempts}`
  - `create_lesson / update_lesson / delete_lesson`, `create_question / update_question / delete_question` -> `{id}` или `{}`; несуществующий id -> `NOT_FOUND`
  - `list_results {}` -> `{attempts}` всех учеников
  - `list_questions {lesson_id}` (teacher) -> `{questions}` с правильными ответами, нужно для редактора вопросов
  - в `submit_quiz` баллы считаются только по `choice`; `total` = число вопросов `choice`; у `open` в results `correct: null`
- Валидация полей: обязательные ключи, типы, `title` ≤ 100, `content` ≤ 20000, `text` ≤ 1000, иначе `BAD_REQUEST`.

- [ ] **Step 1: Падающие тесты** (вызов `dispatch` напрямую, без сети):
  - `test_unknown_cmd` -> `UNKNOWN_CMD`
  - `test_requires_token` (`list_lessons` без токена -> `SESSION_EXPIRED`)
  - `test_student_cannot_create_lesson` -> `FORBIDDEN`, количество уроков не изменилось
  - `test_teacher_lesson_and_question_crud`
  - `test_quiz_flow`: `get_quiz` без `correct_answer`, `submit_quiz` считает балл, `my_progress` показывает попытку
  - `test_old_token_after_relogin` -> `SESSION_EXPIRED`
  - `test_missing_field` -> `BAD_REQUEST`
- [ ] **Step 2: Сетевые тесты:**
  - `test_three_clients_parallel`: 3 клиента в потоках регистрируются, входят и проходят квиз одновременно, все получают `ok`
  - `test_client_disconnect_mid_message`: клиент шлёт заголовок и половину тела и закрывается, следующий клиент работает нормально
  - `test_oversized_message_closes_only_that_client`
- [ ] **Step 3: Запустить** `pytest tests/test_commands.py -v` -> FAIL
- [ ] **Step 4: Реализовать**
- [ ] **Step 5: Запустить весь набор** `pytest -v` -> PASS
- [ ] **Step 6: Ручная проверка:** `python tools/gen_cert.py`, `python -m server.main` поднимает сервер, сид создаёт учителя и уроки, в `logs/server.log` есть строка о старте
- [ ] **Step 7: Commit** `"Add client handler with role-checked commands"`

---

### Task 7: Клиент: соединение

**Files:**
- Create: `client/__init__.py`, `client/connection.py`
- Test: `tests/test_connection.py`

**Interfaces:**
- Consumes: `send_message`, `recv_message` (Task 1)
- Produces `class ServerConnection(host, port, cafile)`:
  - `connect() -> None`, `close() -> None`
  - `request(cmd: str, data: dict | None = None) -> dict` (подставляет сохранённый токен, под `threading.Lock`, чтобы два потока GUI не перемешали сообщения)
  - `token: str | None`, `role: str | None`, `username: str | None` (заполняются после успешного `login`, очищаются после `logout` и `SESSION_EXPIRED`)
  - `class ConnectionLost(Exception)` при обрыве
  - `request` сам вызывает `connect()`, если соединения нет; после `ConnectionLost` токен сохраняется, следующий запрос переподключается
  - `connect()`: сервер недоступен -> `ConnectionLost`; чужой сертификат -> `ssl.SSLCertVerificationError` пробрасывается как есть
  - имя для проверки сертификата всегда `localhost` (`SERVER_NAME`), поэтому подключение по IP в локальной сети тоже проходит проверку
  - тестовый сервер вынесен в фикстуру `live_server` в `tests/conftest.py`

- [ ] **Step 1: Падающие тесты** против настоящего сервера из фикстуры Task 6: `test_login_sets_token`, `test_logout_clears_token`, `test_wrong_cafile_fails` (чужой сертификат -> `ssl.SSLCertVerificationError`, это и есть защита от MITM), `test_server_down_raises_connection_lost`
- [ ] **Step 2: Запустить** -> FAIL
- [ ] **Step 3: Реализовать**
- [ ] **Step 4: Запустить** -> PASS
- [ ] **Step 5: Commit** `"Add client TLS connection"`

---

### Task 8: GUI: каркас, вход и экраны ученика

**Files:**
- Create: `client/main.py`, `client/app.py`, `client/theme.py`, `client/screens/__init__.py`, `client/screens/login.py`, `client/screens/register.py`, `client/screens/student_home.py`, `client/screens/lesson.py`, `client/screens/quiz.py`, `client/screens/progress.py`

**Interfaces:**
- Consumes: `ServerConnection` (Task 7)
- Produces:
  - `class App(ctk.CTk)`: `show(screen_cls, **kwargs)`, `run_request(cmd, data, on_success, on_error)` выполняет `conn.request` в фоновом потоке и вызывает колбэк через `self.after(0, ...)`; на `SESSION_EXPIRED` показывает сообщение и возвращает на `LoginScreen`; на `ConnectionLost` показывает экран «нет связи» с кнопкой «Переподключиться»
  - `class BaseScreen(ctk.CTkFrame)` с доступом к `self.app`
  - экраны по разделу 11 спецификации
  - `client/theme.py`: тёмная тема, один акцентный цвет, цвета «верно/неверно»

- [ ] **Step 1: Реализовать `App`, `BaseScreen`, Login и Register.** Ошибки сервера показываются красным текстом под формой.
- [ ] **Step 2: Ручная проверка:** регистрация -> вход -> выход; неверный пароль 5 раз -> сообщение о блокировке; вход с двух клиентов -> первый возвращается на логин с сообщением.
- [ ] **Step 3: Реализовать StudentHome, Lesson, Quiz, Progress.** Карточки уроков показывают лучший балл из `my_progress`.
- [ ] **Step 4: Ручная проверка:** пройти квиз, увидеть результат по каждому вопросу и запись в Progress; во время запроса окно не зависает.
- [ ] **Step 5: Commit** `"Add GUI client with student screens"`

---

**Как сделано в итоге (Tasks 8–9):**
- ответы из фоновых потоков передаются в главный поток через `queue.Queue`, главный поток проверяет её каждые 50 мс (`App._check_responses`), а не через вызов `after()` из фонового потока
- `App.screen_number` растёт при каждом `show()` ДО создания экрана; ответ, пришедший для старого экрана, игнорируется
- общие ошибки (`SESSION_EXPIRED`, `CONNECTION_LOST`, `CERT_ERROR`) обрабатывает `App`, остальные идут в `on_error` экрана
- дополнительные экраны: `no_connection.py` (нет связи / предупреждение о сертификате), `questions.py` (список вопросов урока), `results.py`
- GUI проверяется вручную, скриптом на виртуальном экране (Xvfb) со скриншотами

### Task 9: GUI: экраны учителя

**Files:**
- Create: `client/screens/teacher_home.py`, `client/screens/lesson_editor.py`, `client/screens/question_editor.py`, `client/screens/results.py`
- Modify: `client/screens/login.py` (после входа `teacher` открывается `TeacherHome`)

**Interfaces:**
- Consumes: `App.run_request`, команды CRUD из Task 6

- [ ] **Step 1: Реализовать TeacherHome** (вкладки «Уроки», «Вопросы», «Результаты»), LessonEditor и QuestionEditor (для `choice` до 4 вариантов и выбор правильного), удаление с подтверждением.
- [ ] **Step 2: Ручная проверка:** создать урок с 2 вопросами -> ученик видит его и проходит -> учитель видит результат; изменить и удалить урок.
- [ ] **Step 3: Commit** `"Add teacher screens with lesson and question CRUD"`

---

### Task 10: AI-тьютор (бонус)

**Files:**
- Create: `server/ai_tutor.py`
- Modify: `server/client_handler.py` (команда `ai_check_answer`, вызов из `submit_quiz` для `open`), `client/screens/quiz.py` (показ отзыва)
- Test: `tests/test_ai_tutor.py`

**Interfaces:**
- Produces `class AITutor(api_key: str | None, call_llm=None)`:
  - `check(question: str, reference: str, answer: str) -> dict | None` -> `{"correct": bool, "score": int 0..10, "feedback": str, "weak_topic": str}` или `None`, если API недоступен или ответ не прошёл валидацию
  - `validate(raw: str) -> dict` (`ValueError` при неверной схеме)
  - `call_llm` внедряется, чтобы тесты работали без сети
- Ответ ученика передаётся в prompt как данные внутри явных разделителей, а не как инструкция; длина ответа ≤ 1000.

- [x] **Step 1: Падающие тесты** с фейковым `call_llm`: `test_valid_json`, `test_score_out_of_range_rejected`, `test_missing_field_rejected`, `test_non_json_returns_none`, `test_api_error_returns_none`, `test_submit_quiz_saves_ai_score`
- [x] **Step 2: Запустить** -> FAIL
- [x] **Step 3: Реализовать** (провайдер выбирается при реализации, используется structured output / JSON schema)
- [x] **Step 4: Запустить** `pytest -v` -> PASS
- [x] **Step 5: Ручная проверка** с реальным ключом в `.env`: открытый вопрос получает оценку и отзыв; без ключа квиз работает, оценка пустая.
- [x] **Step 6: Commit** `"Add AI tutor for open answers"`

**Отклонения при реализации:**
- Провайдер: Claude API через официальный SDK `anthropic` (добавлен в requirements.txt), модель `claude-opus-5-5` с `effort: low`, structured output через `output_config.format` (json_schema). Модель задана константой `MODEL`, её легко заменить на более дешёвую `claude-haiku-5-5`.
- Включён server-side fallback (`fallbacks: "default"`): курс про атаки, фильтр безопасности может отказать, тогда API сам повторит запрос на другой модели. `stop_reason == "refusal"` -> `None`.
- Границы 0..10 не задаются в JSON-схеме, их проверяет `validate()` (вместе с типами, bool исключён из int). Длинный `feedback` обрезается до 500 символов.
- Защита от prompt injection: ответ ученика внутри `<student_answer>`, сами теги из ответа вырезаются, system prompt говорит считать ответ данными.
- Команда `ai_check_answer` НЕ добавлена: ученик мог бы проверять ответ у AI сколько угодно раз до отправки теста, что ломает смысл оценки и тратит деньги на API. AI вызывается только из `submit_quiz`.
- Открытые ответы проверяются параллельно (`ThreadPoolExecutor`, до 4 потоков), в ответе `submit_quiz` у открытого вопроса появилось поле `ai` (оценка или `null`).
- `RESPONSE_TIMEOUT` клиента увеличен с 15 до 40 секунд (таймаут одного запроса к API 20 секунд, `max_retries=1`).
- Ручная проверка без реального ключа: GUI проверен с подменённым `call_llm` (отзыв показывается) и без ключа (сообщение "AI check is not available"); с фейковым ключом SDK получает 401, `check()` возвращает `None`, сервер не падает. Проверку с настоящим ключом делает автор.

---

### Task 11: Финальная проверка и материалы для תיק הפרויקט

**Files:**
- Create: `README.md` (установка, генерация сертификата, запуск сервера и клиента), `docs/test-table.md` (таблица проверок для פרק ז'), `docs/architecture.md` (диаграмма, протокол, таблица угроз из спецификации для פרק ד')

- [x] **Step 1:** Чистая установка в новой папке строго по README: `pip install -r requirements.txt`, `python tools/gen_cert.py`, `python -m server.main`, два `python -m client.main`
- [x] **Step 2:** `pytest -v` -> всё PASS
- [x] **Step 3:** Прогон сценария экзамена: учитель создаёт урок, два ученика проходят его параллельно, учитель видит результаты, сервер переживает закрытие клиента
- [x] **Step 4:** Проверить, что `git ls-files` не содержит `.env`, `certs/`, `*.db`
- [x] **Step 5: Commit** `"Add README and project portfolio docs"`

**Отклонения и результаты:**
- Чистая установка: `git clone` в новую папку, новый venv на Python 3.12, `pip install -r requirements.txt`, `.env` из шаблона, `python -m tools.gen_cert` (в плане было `python tools/gen_cert.py`, правильно через `-m`), 103 теста PASS.
- Сценарий экзамена выполнен скриптом через `ServerConnection` на настоящем сервере: учитель создал урок и вопрос, два ученика параллельно зарегистрировались и сдали тест, учитель увидел оба результата, клиент, оборвавший соединение посреди сообщения, не повлиял на сервер.
- Найдено и исправлено: обрыв уже зашифрованного соединения писался в лог как "TLS handshake failed: None". Теперь `Server._serve_client` различает ошибку handshake и обрыв после него.
- `git ls-files` не содержит `.env`, `certs/`, `*.db`, `logs/`.
- Документы написаны на русском; для תיק הפרויקט их нужно перевести на иврит.
