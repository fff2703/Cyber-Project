"""
Обработчик одного клиента

Для каждого подключённого клиента сервер создаёт свой ClientHandler
и запускает его метод run() в отдельном потоке

Путь одного запроса:
    recv_message -> dispatch -> проверка токена и роли -> метод команды -> send_message
"""

import logging
from concurrent.futures import ThreadPoolExecutor

from common.protocol import ProtocolError, recv_message, send_message, ok, error
from server.auth import AuthError
from server.validation import (
    RequestError, get_str, get_int, get_question_fields,
    TITLE_MAX, TOPIC_MAX, CONTENT_MAX, ANSWER_MAX,
)

log = logging.getLogger("webshield.handler")

# кому разрешена команда
NO_LOGIN = None        # без входа: регистрация и вход
ANY_ROLE = "any"       # любой вошедший пользователь
STUDENT = "student"
TEACHER = "teacher"


class ClientHandler:

    def __init__(self, sock, addr, db, auth, sessions, ai_tutor=None):
        self.sock = sock
        self.ip = addr[0]
        self.db = db
        self.auth = auth
        self.sessions = sessions
        self.ai_tutor = ai_tutor  # None = сервер работает без AI

        # таблица команд: имя -> (метод, кому разрешено)
        # добавить команду = добавить строку сюда и написать метод
        self.commands = {
            "register":        (self.cmd_register, NO_LOGIN),
            "login":           (self.cmd_login, NO_LOGIN),
            "logout":          (self.cmd_logout, ANY_ROLE),
            "list_lessons":    (self.cmd_list_lessons, ANY_ROLE),
            "get_lesson":      (self.cmd_get_lesson, ANY_ROLE),
            "get_quiz":        (self.cmd_get_quiz, STUDENT),
            "submit_quiz":     (self.cmd_submit_quiz, STUDENT),
            "my_progress":     (self.cmd_my_progress, STUDENT),
            "create_lesson":   (self.cmd_create_lesson, TEACHER),
            "update_lesson":   (self.cmd_update_lesson, TEACHER),
            "delete_lesson":   (self.cmd_delete_lesson, TEACHER),
            "list_questions":  (self.cmd_list_questions, TEACHER),
            "create_question": (self.cmd_create_question, TEACHER),
            "update_question": (self.cmd_update_question, TEACHER),
            "delete_question": (self.cmd_delete_question, TEACHER),
            "list_results":    (self.cmd_list_results, TEACHER),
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
        return ok({"lesson": lesson})

    # ---------- ученик ----------

    def cmd_get_quiz(self, data, user, request):
        lesson = self._find_lesson(get_int(data, "lesson_id"))
        # include_answers=False: правильные ответы не уходят к ученику
        questions = self.db.get_questions(lesson["id"], include_answers=False)
        return ok({"questions": questions})

    def cmd_submit_quiz(self, data, user, request):
        """
        answers: {"id вопроса": "ответ"}
        Вопросы с вариантами проверяются здесь же, на сервере
        Открытые ответы проверяет AI-тьютор (если он включён),
        в общий счёт score/total они не входят
        """
        lesson = self._find_lesson(get_int(data, "lesson_id"))
        answers = data.get("answers")
        if not isinstance(answers, dict):
            raise RequestError("BAD_REQUEST", "Field 'answers' must be an object")

        questions = self.db.get_questions(lesson["id"], include_answers=True)
        score = 0
        total = 0
        results = []
        open_answers = []

        for q in questions:
            # в JSON ключи всегда строки, поэтому ищем по str(id)
            answer = answers.get(str(q["id"]))
            if answer is not None and (not isinstance(answer, str) or len(answer) > ANSWER_MAX):
                raise RequestError("BAD_REQUEST", "Every answer must be text up to 1000 characters")

            if q["kind"] == "choice":
                total += 1
                correct = answer == q["correct_answer"]
                if correct:
                    score += 1
                results.append({"question_id": q["id"], "correct": correct})
            else:
                # открытый вопрос: "correct" здесь не ставим, оценку даст AI
                item = {"question_id": q["id"], "correct": None, "ai": None}
                results.append(item)
                if answer:
                    open_answers.append((q, answer, item))

        ai_results = self._check_open_answers(open_answers)

        attempt_id = self.db.save_attempt(user["id"], lesson["id"], score, total)
        for (q, answer, item), ai in zip(open_answers, ai_results):
            item["ai"] = ai
            if ai is None:
                self.db.save_open_answer(attempt_id, q["id"], answer)
            else:
                self.db.save_open_answer(attempt_id, q["id"], answer, ai["score"], ai["feedback"])

        return ok({"score": score, "total": total, "results": results})

    def _check_open_answers(self, open_answers):
        """
        Отправляет открытые ответы AI-тьютору и возвращает список оценок
        (оценка или None для каждого ответа, в том же порядке)
        Ответы проверяются параллельно, в нескольких потоках:
        запрос к API идёт несколько секунд, и ждать их по очереди долго
        """
        if self.ai_tutor is None or not self.ai_tutor.enabled or not open_answers:
            return [None] * len(open_answers)

        def check_one(entry):
            q, answer, _ = entry
            return self.ai_tutor.check(q["text"], q["correct_answer"], answer)

        with ThreadPoolExecutor(max_workers=4) as pool:
            # map сохраняет порядок: i-я оценка относится к i-му ответу
            return list(pool.map(check_one, open_answers))

    def cmd_my_progress(self, data, user, request):
        # user["id"] берётся из сессии, а не из запроса:
        # ученик не может попросить чужой прогресс
        return ok({"attempts": self.db.list_attempts(user["id"])})

    # ---------- учитель: уроки ----------

    def _lesson_fields(self, data):
        return (
            get_str(data, "title", TITLE_MAX),
            get_str(data, "topic", TOPIC_MAX),
            get_str(data, "content", CONTENT_MAX),
            get_int(data, "order_num"),
        )

    def cmd_create_lesson(self, data, user, request):
        title, topic, content, order_num = self._lesson_fields(data)
        lesson_id = self.db.create_lesson(title, topic, content, order_num, user["id"])
        return ok({"id": lesson_id})

    def cmd_update_lesson(self, data, user, request):
        lesson_id = get_int(data, "lesson_id")
        title, topic, content, order_num = self._lesson_fields(data)
        if not self.db.update_lesson(lesson_id, title, topic, content, order_num):
            raise RequestError("NOT_FOUND", "Lesson not found")
        return ok()

    def cmd_delete_lesson(self, data, user, request):
        if not self.db.delete_lesson(get_int(data, "lesson_id")):
            raise RequestError("NOT_FOUND", "Lesson not found")
        return ok()

    # ---------- учитель: вопросы ----------

    def cmd_list_questions(self, data, user, request):
        lesson = self._find_lesson(get_int(data, "lesson_id"))
        # учителю нужны правильные ответы, чтобы их редактировать
        return ok({"questions": self.db.get_questions(lesson["id"], include_answers=True)})

    def cmd_create_question(self, data, user, request):
        lesson = self._find_lesson(get_int(data, "lesson_id"))
        kind = data.get("kind")
        text, options, correct = get_question_fields(data, kind)
        question_id = self.db.create_question(lesson["id"], kind, text, options, correct)
        return ok({"id": question_id})

    def cmd_update_question(self, data, user, request):
        question = self.db.get_question(get_int(data, "question_id"))
        if question is None:
            raise RequestError("NOT_FOUND", "Question not found")
        # тип вопроса не меняется, проверяем поля по старому типу
        text, options, correct = get_question_fields(data, question["kind"])
        self.db.update_question(question["id"], text, options, correct)
        return ok()

    def cmd_delete_question(self, data, user, request):
        if not self.db.delete_question(get_int(data, "question_id")):
            raise RequestError("NOT_FOUND", "Question not found")
        return ok()

    def cmd_list_results(self, data, user, request):
        return ok({"attempts": self.db.list_attempts()})

    # ---------- общее ----------

    def _find_lesson(self, lesson_id):
        lesson = self.db.get_lesson(lesson_id)
        if lesson is None:
            raise RequestError("NOT_FOUND", "Lesson not found")
        return lesson
