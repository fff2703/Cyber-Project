import customtkinter as ctk

from client import theme
from client.screens import results_view
from client.screens.base import BaseScreen


class SubmissionScreen(BaseScreen):
    """
    Учитель смотрит одну сдачу ученика:
    код, все результаты (и скрытые тоже), отзыв AI,
    запуск кода со своим входом и комментарий для ученика
    """

    def __init__(self, app, submission_id):
        super().__init__(app)
        self.submission_id = submission_id
        self.code = ""
        self.add_header("Submission", back=self.open_list)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=15)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.build_left(body)
        self.build_right(body)

        self.app.run_request("get_submission", {"submission_id": submission_id},
                             on_success=self.on_submission)

    # ---------- как выглядит экран ----------

    def build_left(self, body):
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self.title_label = ctk.CTkLabel(left, text="Loading...", font=theme.heading_font(), anchor="w")
        self.title_label.pack(fill="x")
        self.code_box = results_view.make_code_box(left, height=200)
        self.code_box.pack(fill="both", expand=True, pady=(6, 8))

        # запуск кода ученика со своим входом
        ctk.CTkLabel(left, text="Run this code with your own input", font=theme.small_font(),
                     text_color=theme.MUTED_TEXT, anchor="w").pack(fill="x")
        run_row = ctk.CTkFrame(left, fg_color="transparent")
        run_row.pack(fill="x")
        self.custom_input = ctk.CTkTextbox(run_row, font=theme.code_font(), height=60)
        self.custom_input.pack(side="left", fill="x", expand=True)
        self.run_button = theme.button(run_row, text="Run", width=80, command=self.run_custom,
                                       **theme.SECONDARY_BUTTON)
        self.run_button.pack(side="left", padx=(10, 0))
        self.run_output = ctk.CTkLabel(left, text="", font=theme.code_font(), anchor="w",
                                       justify="left", wraplength=480)
        self.run_output.pack(fill="x", pady=(4, 8))

        # комментарий учителя: ученик увидит его на экране задачи
        ctk.CTkLabel(left, text="Comment for the student", font=theme.small_font(),
                     text_color=theme.MUTED_TEXT, anchor="w").pack(fill="x")
        self.comment = ctk.CTkTextbox(left, font=theme.text_font(), wrap="word", height=60)
        self.comment.pack(fill="x")
        comment_row = ctk.CTkFrame(left, fg_color="transparent")
        comment_row.pack(fill="x", pady=(6, 0))
        theme.button(comment_row, text="Save comment", width=130, command=self.save_comment).pack(side="left")
        self.status = ctk.CTkLabel(comment_row, text="", anchor="w")
        self.status.pack(side="left", padx=10)

    def build_right(self, body):
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        self.summary = ctk.CTkLabel(right, text="Results", font=theme.heading_font(), anchor="w")
        self.summary.pack(fill="x")
        self.results = ctk.CTkScrollableFrame(right)
        self.results.pack(fill="both", expand=True, pady=(6, 0))

    # ---------- данные с сервера ----------

    def on_submission(self, data):
        sub = data["submission"]
        self.code = sub["code"]
        self.title_label.configure(text=f"{sub['username']}: {sub['task_title']}  ({sub['created_at']} UTC)")
        self.code_box.insert("1.0", sub["code"])
        # код ученика только читаем: запускается всегда сохранённый self.code
        self.code_box.configure(state="disabled")
        if sub["teacher_comment"]:
            self.comment.insert("1.0", sub["teacher_comment"])

        all_passed = sub["passed"] == sub["total"]
        self.summary.configure(text=f"{sub['passed']}/{sub['total']} tests passed",
                               text_color=theme.SUCCESS_TEXT if all_passed else theme.ERROR_TEXT)
        if sub["ai_feedback"]:
            results_view.add_feedback(self.results, sub["ai_feedback"])
        # учитель получает и скрытые тесты целиком, поэтому карточки показывают их вход и вывод
        results_view.add_test_results(self.results, sub["tests"])

    def run_custom(self):
        self.run_button.configure(state="disabled")
        self.run_output.configure(text="Running...", text_color=theme.MUTED_TEXT)
        data = {"code": self.code, "input": self.custom_input.get("1.0", "end-1c")}
        self.app.run_request("run_custom", data, on_success=self.on_run, on_error=self.on_run_error)

    def on_run(self, data):
        self.run_button.configure(state="normal")
        result = data["result"]
        text = result["stdout"] or "(no output)"
        color = theme.TEXT
        if result["status"] != "ok":
            text = f"[{result['status']}]\n{result['stdout']}{result['stderr']}"
            color = theme.ERROR_TEXT
        self.run_output.configure(text=results_view.cut(text), text_color=color)

    def on_run_error(self, message):
        self.run_button.configure(state="normal")
        self.run_output.configure(text=message, text_color=theme.ERROR_TEXT)

    def save_comment(self):
        data = {"submission_id": self.submission_id, "comment": self.comment.get("1.0", "end-1c").strip()}
        self.app.run_request("comment_submission", data,
                             on_success=lambda result: self.set_status(self.status, "Saved"),
                             on_error=lambda message: self.set_status(self.status, message, is_error=True))

    def open_list(self):
        from client.screens.submissions import SubmissionsScreen
        self.app.show(SubmissionsScreen)
