import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen
from client.screens import results_view

# AI пишет отзыв в фоне: спрашиваем сервер раз в 2 секунды, не больше 15 раз (30 секунд)
POLL_EVERY_MS = 2000
POLL_MAX = 15


class TaskScreen(BaseScreen):
    """
    Задача для ученика: слева условие и редактор кода, справа результаты
    Check - только видимые тесты, ничего не сохраняется
    Submit - все тесты, результат сохраняется, потом приходит отзыв AI
    """

    def __init__(self, app, task_id):
        super().__init__(app)
        self.task_id = task_id
        self.task = None
        self.polls_left = 0
        self.header = self.add_header("Task", back=self.back_to_lesson)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=15)
        # левая колонка шире правой
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        self.build_left(body)
        self.build_right(body)

        self.app.run_request("get_task", {"task_id": task_id}, on_success=self.on_task)

    # ---------- как выглядит экран ----------

    def build_left(self, body):
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self.title_label = ctk.CTkLabel(left, text="Loading...", font=theme.title_font(), anchor="w")
        self.title_label.pack(fill="x")

        # условие задачи: только для чтения
        self.statement = ctk.CTkTextbox(left, font=theme.text_font(), wrap="word", height=100,
                                        border_spacing=10)
        self.statement.pack(fill="x", pady=(8, 8))

        ctk.CTkLabel(left, text="Your code", font=theme.small_font(), text_color=theme.MUTED_TEXT,
                     anchor="w").pack(fill="x")
        self.editor = results_view.make_code_box(left)
        self.editor.pack(fill="both", expand=True, pady=(2, 8))

        buttons = ctk.CTkFrame(left, fg_color="transparent")
        buttons.pack(fill="x")
        self.check_button = theme.button(buttons, text="Check", width=120, state="disabled",
                                         command=self.check, **theme.SECONDARY_BUTTON)
        self.check_button.pack(side="left")
        self.submit_button = theme.button(buttons, text="Submit", width=120, state="disabled",
                                          command=self.submit)
        self.submit_button.pack(side="left", padx=10)

        self.status = ctk.CTkLabel(left, text="", anchor="w", justify="left", wraplength=500)
        self.status.pack(fill="x", pady=(6, 0))

    def build_right(self, body):
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")

        self.summary = ctk.CTkLabel(right, text="Results", font=theme.heading_font(), anchor="w")
        self.summary.pack(fill="x")
        self.results = ctk.CTkScrollableFrame(right)
        self.results.pack(fill="both", expand=True, pady=(8, 0))
        ctk.CTkLabel(self.results, text="Press Check to run the example tests.",
                     text_color=theme.MUTED_TEXT).pack(pady=20)

    # ---------- данные с сервера ----------

    def on_task(self, data):
        self.task = data["task"]
        self.title_label.configure(text=self.task["title"])
        self.statement.insert("1.0", self.task["statement"])
        self.statement.configure(state="disabled")
        self.editor.insert("1.0", self.task["starter_code"])
        self.set_buttons(True)
        # если ученик уже сдавал эту задачу, покажем последнюю сдачу
        self.app.run_request("my_progress", on_success=self.on_progress)

    def on_progress(self, data):
        for row in data["results"]:
            if row["task_id"] == self.task_id:
                self.load_submission(row["last_submission_id"], replace_code=True)

    def load_submission(self, submission_id, replace_code=False):
        def on_success(data):
            self.show_submission(data["submission"], replace_code)
        self.app.run_request("get_submission", {"submission_id": submission_id}, on_success=on_success)

    # ---------- кнопки ----------

    def get_code(self):
        # "end-1c": без последнего переноса строки, который Tkinter добавляет сам
        return self.editor.get("1.0", "end-1c")

    def set_buttons(self, enabled):
        state = "normal" if enabled else "disabled"
        self.check_button.configure(state=state)
        self.submit_button.configure(state=state)

    def check(self):
        self.start_request()
        self.app.run_request("run_check", {"task_id": self.task_id, "code": self.get_code()},
                             on_success=self.on_check, on_error=self.on_error)

    def submit(self):
        self.start_request()
        self.app.run_request("submit_code", {"task_id": self.task_id, "code": self.get_code()},
                             on_success=self.on_submit, on_error=self.on_error)

    def start_request(self):
        # пока идёт проверка, второй раз нажать нельзя
        self.set_buttons(False)
        self.polls_left = 0
        self.set_status(self.status, "Checking...")

    def on_check(self, data):
        self.set_buttons(True)
        self.status.configure(text="")
        tests = data["tests"]
        passed = sum(1 for t in tests if t["passed"])
        self.show_results(f"Check: {passed}/{len(tests)} example tests passed", passed == len(tests), tests)

    def on_submit(self, data):
        self.set_buttons(True)
        all_passed = data["passed"] == data["total"]
        self.show_results(f"Submitted: {data['passed']}/{data['total']} tests passed", all_passed, data["tests"])
        if data["ai_pending"]:
            self.set_status(self.status, "Waiting for AI feedback...")
            self.polls_left = POLL_MAX
            self.after(POLL_EVERY_MS, lambda: self.poll_feedback(data["submission_id"]))
        else:
            self.status.configure(text="")

    def on_error(self, message):
        # BUSY, RUNNER_DOWN, слишком длинный код и т.д.: показываем текст сервера
        self.set_buttons(True)
        self.set_status(self.status, message, is_error=True)

    # ---------- отзыв AI ----------

    def poll_feedback(self, submission_id):
        # пока ждали, ученик мог уйти с экрана: тогда виджетов уже нет
        if not self.winfo_exists() or self.polls_left <= 0:
            return
        self.polls_left -= 1

        def on_success(data):
            sub = data["submission"]
            if sub["ai_feedback"] is not None:
                self.status.configure(text="")
                self.show_submission(sub)
            elif self.polls_left > 0:
                self.after(POLL_EVERY_MS, lambda: self.poll_feedback(submission_id))
            else:
                self.set_status(self.status, "AI feedback is not available right now")

        self.app.run_request("get_submission", {"submission_id": submission_id}, on_success=on_success)

    # ---------- правая колонка ----------

    def show_results(self, title, all_passed, tests, feedback=None, comment=None):
        color = theme.SUCCESS_TEXT if all_passed else theme.ERROR_TEXT
        self.summary.configure(text=title, text_color=color)
        results_view.clear(self.results)
        if comment:
            results_view.add_note(self.results, "Teacher comment", comment)
        if feedback:
            results_view.add_feedback(self.results, feedback)
        results_view.add_test_results(self.results, tests)

    def show_submission(self, sub, replace_code=False):
        """Сохранённая сдача: результаты, отзыв AI и комментарий учителя"""
        if replace_code:
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", sub["code"])
        title = f"Last submission: {sub['passed']}/{sub['total']} tests passed"
        self.show_results(title, sub["passed"] == sub["total"], sub["tests"],
                          sub["ai_feedback"], sub["teacher_comment"])

    def back_to_lesson(self):
        if self.task is None:
            self.app.show_home()
            return
        from client.screens.lesson import LessonScreen
        self.app.show(LessonScreen, lesson_id=self.task["lesson_id"])
