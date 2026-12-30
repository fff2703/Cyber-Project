import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class SubmissionsScreen(BaseScreen):
    """Учитель: лучший результат каждого ученика по каждой задаче"""

    def __init__(self, app):
        super().__init__(app)
        self.add_header("Student results", back=self.app.show_home)

        self.table = ctk.CTkScrollableFrame(self, **theme.CARD_STYLE)
        self.table.pack(fill="both", expand=True, padx=20, pady=20)

        self.app.run_request("list_submissions", on_success=self.on_results)

    def on_results(self, data):
        rows = []
        for row in data["results"]:
            rows.append([
                row["username"],
                row["lesson_title"],
                row["task_title"],
                f"{row['best_passed']}/{row['total']}",
                row["attempts"],
            ])
        headers = ["Student", "Lesson", "Task", "Best result", "Attempts", ""]
        self.make_table(self.table, headers, rows)

        # в последней колонке кнопка: открыть последнюю сдачу этой задачи
        # строки таблицы начинаются с 2: строка 0 - заголовки, строка 1 - линия
        for r, row in enumerate(data["results"], start=2):
            theme.button(
                self.table, text="Open", width=70, height=26, **theme.SECONDARY_BUTTON,
                command=lambda sub_id=row["last_submission_id"]: self.open_submission(sub_id),
            ).grid(row=r, column=5, sticky="e", padx=15, pady=3)

    def open_submission(self, submission_id):
        from client.screens.submission import SubmissionScreen
        self.app.show(SubmissionScreen, submission_id=submission_id)
