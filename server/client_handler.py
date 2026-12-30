"""
Обработчик одного клиента

Для каждого подключённого клиента сервер создаёт свой ClientHandler
и запускает его метод run() в отдельном потоке

Путь одного запроса:
    recv_message -> dispatch -> проверка токена и роли -> метод команды -> send_message
"""

import hashlib
import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from common.protocol import ProtocolError, error, ok, recv_message, send_message
from server.auth import AuthError
from server.checker import ActiveChecks, count_passed, for_student, for_teacher, grade
from server.runner_client import RunnerDown
from server.validation import (
    CODE_MAX,
    COMMENT_MAX,
    CONTENT_MAX,
    STATEMENT_MAX,
    TEST_IO_MAX,
    TITLE_MAX,
    TOPIC_MAX,
    RequestError,
    get_code,
    get_int,
    get_str,
    get_tests,
    get_text,
    get_video_url,
)

log = logging.getLogger("codecell.handler")

# кому разрешена команда
NO_LOGIN = None        # без входа: регистрация и вход
ANY_ROLE = "any"       # любой вошедший пользователь
STUDENT = "student"
TEACHER = "teacher"


class ClientHandler:

    def __init__(self, sock, addr, db, auth, sessions, ai_tutor=None, runner=None, active_checks=None):
        self.sock = sock
        self.ip = addr[0]
        self.db = db
        self.auth = auth
        self.sessions = sessions
        self.ai_tutor = ai_tutor  # None = сервер работает без AI
        self.runner = runner      # RunnerClient, None = проверка кода недоступна
        # общий на весь сервер список учеников, у которых идёт проверка
        self.active_checks = active_checks if active_checks is not None else ActiveChecks()
        # фоновые потоки AI-отзывов (в тестах их ждут через join)
        self.review_threads = []

        # таблица команд: имя -> (метод, кому разрешено)
        # добавить команду = добавить строку сюда и написать метод
        self.commands = {
            "register":           (self.cmd_register, NO_LOGIN),
            "login":              (self.cmd_login, NO_LOGIN),
            "logout":             (self.cmd_logout, ANY_ROLE),
            "list_lessons":       (self.cmd_list_lessons, ANY_ROLE),
            "get_lesson":         (self.cmd_get_lesson, ANY_ROLE),
            "get_task":           (self.cmd_get_task, ANY_ROLE),
            "get_submission":     (self.cmd_get_submission, ANY_ROLE),
            "run_check":          (self.cmd_run_check, STUDENT),
            "submit_code":        (self.cmd_submit_code, STUDENT),
            "my_progress":        (self.cmd_my_progress, STUDENT),
            "create_lesson":      (self.cmd_create_lesson, TEACHER),
            "update_lesson":      (self.cmd_update_lesson, TEACHER),
            "delete_lesson":      (self.cmd_delete_lesson, TEACHER),
            "save_task":          (self.cmd_save_task, TEACHER),
            "delete_task":        (self.cmd_delete_task, TEACHER),
            "list_submissions":   (self.cmd_list_submissions, TEACHER),
            "run_custom":         (self.cmd_run_custom, TEACHER),
            "comment_submission": (self.cmd_comment_submission, TEACHER),
        }

    # ---------- главный цикл ----------

    def run(self):
        """Читает запросы клиента, пока он не отключится"""
        while True:
            try:
                request = recv_message(self.sock)
            except ProtocolError as e:
                send_message(self.sock, error(e.code, str(e)))
                if e.code == "MSG_TOO_LARGE":
                    # тело огромного сообщения мы не читали, поток байтов
                    # сбился, поэтому дальше общаться нельзя: закрываем
                    return
                # битый JSON прочитан целиком, можно ждать следующий запрос
                continue

            if request is None:
                # клиент закрыл соединение
                return

            response = self.dispatch(request)
            send_message(self.sock, response)

    def dispatch(self, request):
        """Проверяет запрос, находит команду и выполняет её"""
        cmd = request.get("cmd")
        if not isinstance(cmd, str) or cmd not in self.commands:
            return error("UNKNOWN_CMD", "Unknown command")

        data = request.get("data", {})
        if not isinstance(data, dict):
            return error("BAD_REQUEST", "Field 'data' must be an object")

        method, allowed = self.commands[cmd]

        # проверка входа и роли: права проверяются ТОЛЬКО на сервере
        user = None
        if allowed is not NO_LOGIN:
            user = self.sessions.get(request.get("token"))
            if user is None:
                return error("SESSION_EXPIRED", "Please log in again")
            if allowed != ANY_ROLE and user["role"] != allowed:
                log.warning("Forbidden: %s (%s) tried %s", user["username"], user["role"], cmd)
                return error("FORBIDDEN", "You are not allowed to do this")

        try:
            return method(data, user, request)
        except (RequestError, AuthError) as e:
            # ожидаемые ошибки: неверные данные, неверный пароль и т.д.
            return error(e.code, str(e))
        except Exception:
            # ошибка в нашем коде: пишем подробности в лог,
            # а клиенту отправляем общее сообщение без деталей
            log.exception("Error while handling %s", cmd)
            return error("SERVER_ERROR", "Internal server error")

    # ---------- вход и выход ----------

    def cmd_register(self, data, user, request):
        user_id = self.auth.register(data.get("username"), data.get("password"))
        return ok({"user_id": user_id})

    def cmd_login(self, data, user, request):
        username = get_str(data, "username", 50)
        password = get_str(data, "password", 100)
        user = self.auth.login(username, password, self.ip)
        token = self.sessions.create(user)
        return ok({"token": token, "role": user["role"], "username": user["username"]})

    def cmd_logout(self, data, user, request):
        self.sessions.remove(request.get("token"))
        return ok()

    # ---------- уроки (для всех) ----------

    def cmd_list_lessons(self, data, user, request):
        return ok({"lessons": self.db.list_lessons()})

    def cmd_get_lesson(self, data, user, request):
        lesson = self._find_lesson(get_int(data, "lesson_id"))
        # к уроку прикладываем короткий список его задач
        lesson["tasks"] = [
            {"id": t["id"], "title": t["title"], "order_num": t["order_num"]}
            for t in self.db.list_tasks(lesson["id"])
        ]
        return ok({"lesson": lesson})

    def cmd_get_task(self, data, user, request):
        task = self._find_task(get_int(data, "task_id"))
        tests = self.db.get_tests(task["id"])
        if user["role"] == "teacher":
            task["tests"] = tests
        else:
            # ученику только видимые тесты, скрытые не уходят с сервера вообще
            task["tests"] = [
                {"input": t["input"], "expected_output": t["expected_output"]}
                for t in tests if not t["is_hidden"]
            ]
        return ok({"task": task})

    def cmd_get_submission(self, data, user, request):
        sub = self.db.get_submission(get_int(data, "submission_id"))
        # чужая сдача для ученика выглядит так же, как несуществующая:
        # так нельзя даже узнать, что сдача с таким номером есть
        if sub is None or (user["role"] == "student" and sub["user_id"] != user["id"]):
            raise RequestError("NOT_FOUND", "Submission not found")

        shown = for_teacher(sub["results"]) if user["role"] == "teacher" else for_student(sub["results"])
        return ok({"submission": {
            "id": sub["id"],
            "username": sub["username"],
            "task_id": sub["task_id"],
            "task_title": sub["task_title"],
            "code": sub["code"],
            "passed": sub["passed"],
            "total": sub["total"],
            "tests": shown,
            "ai_feedback": sub["ai_feedback"],
            "teacher_comment": sub["teacher_comment"],
            "created_at": sub["created_at"],
        }})

    # ---------- ученик: проверка кода ----------

    def cmd_run_check(self, data, user, request):
        """Кнопка "Check": только видимые тесты, ничего не сохраняется"""
        task = self._find_task(get_int(data, "task_id"))
        code = get_code(data)
        visible = [t for t in self.db.get_tests(task["id"]) if not t["is_hidden"]]

        self._start_check(user)
        try:
            outputs = self._run(code, [t["input"] for t in visible])
        finally:
            # finally выполняется всегда, даже при ошибке: ученик не "застрянет" в BUSY
            self.active_checks.finish(user["id"])
        return ok({"tests": for_student(grade(visible, outputs))})

    def cmd_submit_code(self, data, user, request):
        """Кнопка "Submit": все тесты, результат сохраняется"""
        task = self._find_task(get_int(data, "task_id"))
        code = get_code(data)
        tests = self.db.get_tests(task["id"])
        visible = [t for t in tests if not t["is_hidden"]]
        hidden = [t for t in tests if t["is_hidden"]]

        self._start_check(user)
        try:
            outputs_visible, outputs_hidden = self._run_visible_and_hidden(code, visible, hidden)
        finally:
            self.active_checks.finish(user["id"])

        # видимые тесты идут первыми, нумерация results от 1 по этому порядку
        results = grade(visible + hidden, outputs_visible + outputs_hidden)
        passed = count_passed(results)
        code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
        submission_id = self.db.save_submission(
            user["id"], task["id"], code, code_hash, passed, len(results), results
        )
        log.info("%s submitted task %s: %s/%s", user["username"], task["id"], passed, len(results))

        ai_pending = self._start_review(submission_id, task, code, code_hash, results)
        return ok({
            "submission_id": submission_id,
            "passed": passed,
            "total": len(results),
            "tests": for_student(results),
            # True: отзыв AI появится чуть позже, клиент спросит его через get_submission
            "ai_pending": ai_pending,
        })

    def _start_review(self, submission_id, task, code, code_hash, results):
        """
        Запускает AI-отзыв, возвращает True, если отзыв будет
        Ответ ученику уходит сразу, не дожидаясь AI: запрос к API идёт несколько секунд
        """
        if self.ai_tutor is None or not self.ai_tutor.enabled:
            return False

        # такой же код в этой задаче уже получал отзыв: берём его, API не нужен
        cached = self.db.find_feedback(task["id"], code_hash)
        if cached is not None:
            self.db.set_ai_feedback(submission_id, cached)
            return True

        thread = threading.Thread(
            target=self._review_in_background,
            args=(submission_id, task["statement"], code, results),
            daemon=True,
        )
        self.review_threads.append(thread)
        thread.start()
        return True

    def _review_in_background(self, submission_id, statement, code, results):
        """Работает в отдельном потоке: ошибка здесь не должна уронить сервер"""
        try:
            feedback = self.ai_tutor.review(statement, code, results)
            if feedback is not None:
                # False, если за это время задачу удалили: это не ошибка
                self.db.set_ai_feedback(submission_id, feedback)
        except Exception:
            log.exception("AI review failed for submission %s", submission_id)

    def cmd_my_progress(self, data, user, request):
        # user["id"] берётся из сессии, а не из запроса:
        # ученик не может попросить чужой прогресс
        return ok({"results": self.db.list_best_results(user["id"])})

    def _start_check(self, user):
        """
        Занимает "место" ученика на время проверки
        Пока идёт одна проверка, вторую он запустить не может (BUSY)
        После проверки место освобождает active_checks.finish в блоке finally
        """
        if not self.active_checks.try_start(user["id"]):
            raise RequestError("BUSY", "Your previous check is still running")

    def _run(self, code, inputs):
        """Отправляет код в runner, ошибку runner превращает в ответ RUNNER_DOWN"""
        if self.runner is None:
            raise RequestError("RUNNER_DOWN", "Checking is not available right now, try again later")
        try:
            return self.runner.run(code, inputs)
        except RunnerDown as e:
            log.warning("Runner is down: %s", e)
            raise RequestError("RUNNER_DOWN", "Checking is not available right now, try again later")

    def _run_visible_and_hidden(self, code, visible, hidden):
        """
        Видимые и скрытые тесты запускаются в ДВУХ разных контейнерах
        В контейнере с видимыми тестами нет входов скрытых, поэтому код ученика
        не может их прочитать и напечатать в видимом тесте
        Оба запуска идут одновременно, чтобы ученик не ждал дважды
        """
        with ThreadPoolExecutor(max_workers=2) as pool:
            future_visible = pool.submit(self._run, code, [t["input"] for t in visible])
            future_hidden = pool.submit(self._run, code, [t["input"] for t in hidden])
            # result() отдаёт результат или бросает ошибку, случившуюся в потоке
            return future_visible.result(), future_hidden.result()

    # ---------- учитель: уроки ----------

    def _lesson_fields(self, data):
        return (
            get_str(data, "title", TITLE_MAX),
            get_str(data, "topic", TOPIC_MAX),
            get_str(data, "content", CONTENT_MAX),
            get_int(data, "order_num"),
            get_video_url(data),
        )

    def cmd_create_lesson(self, data, user, request):
        title, topic, content, order_num, video_url = self._lesson_fields(data)
        lesson_id = self.db.create_lesson(title, topic, content, order_num, user["id"], video_url)
        return ok({"id": lesson_id})

    def cmd_update_lesson(self, data, user, request):
        lesson_id = get_int(data, "lesson_id")
        title, topic, content, order_num, video_url = self._lesson_fields(data)
        if not self.db.update_lesson(lesson_id, title, topic, content, order_num, video_url):
            raise RequestError("NOT_FOUND", "Lesson not found")
        return ok()

    def cmd_delete_lesson(self, data, user, request):
        if not self.db.delete_lesson(get_int(data, "lesson_id")):
            raise RequestError("NOT_FOUND", "Lesson not found")
        return ok()

    # ---------- учитель: задачи и сдачи ----------

    def cmd_save_task(self, data, user, request):
        """task_id = null создаёт задачу, число меняет существующую"""
        task_id = data.get("task_id")
        if task_id is not None:
            task_id = get_int(data, "task_id")
        lesson = self._find_lesson(get_int(data, "lesson_id"))

        saved_id = self.db.save_task(
            task_id,
            lesson["id"],
            get_str(data, "title", TITLE_MAX),
            get_str(data, "statement", STATEMENT_MAX),
            get_text(data, "starter_code", CODE_MAX),
            get_int(data, "order_num"),
            get_tests(data),
        )
        if saved_id is None:
            raise RequestError("NOT_FOUND", "Task not found")
        return ok({"id": saved_id})

    def cmd_delete_task(self, data, user, request):
        if not self.db.delete_task(get_int(data, "task_id")):
            raise RequestError("NOT_FOUND", "Task not found")
        return ok()

    def cmd_list_submissions(self, data, user, request):
        return ok({"results": self.db.list_best_results()})

    def cmd_run_custom(self, data, user, request):
        """Учитель запускает любой код со своим входом, например код ученика"""
        code = get_code(data)
        stdin_text = get_text(data, "input", TEST_IO_MAX)
        self._start_check(user)
        try:
            output = self._run(code, [stdin_text])[0]
        finally:
            self.active_checks.finish(user["id"])
        return ok({"result": output})

    def cmd_comment_submission(self, data, user, request):
        submission_id = get_int(data, "submission_id")
        comment = get_text(data, "comment", COMMENT_MAX)
        if not self.db.set_teacher_comment(submission_id, comment):
            raise RequestError("NOT_FOUND", "Submission not found")
        return ok()

    # ---------- общее ----------

    def _find_lesson(self, lesson_id):
        lesson = self.db.get_lesson(lesson_id)
        if lesson is None:
            raise RequestError("NOT_FOUND", "Lesson not found")
        return lesson

    def _find_task(self, task_id):
        task = self.db.get_task(task_id)
        if task is None:
            raise RequestError("NOT_FOUND", "Task not found")
        return task

