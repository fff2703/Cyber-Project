import customtkinter as ctk

from client import theme

from client.screens.base import BaseScreen


class ResultsScreen(BaseScreen):
    """Таблица результатов всех учеников для учителя"""

    def __init__(self, app):
        super().__init__(app)
        self.add_header("Student results", back=self.app.show_home)

        self.table = ctk.CTkScrollableFrame(self, **theme.CARD_STYLE)
        self.table.pack(fill="both", expand=True, padx=20, pady=20)

        self.app.run_request("list_results", on_success=self.on_results)

    def on_results(self, data):
        rows = []
        for attempt in reversed(data["attempts"]):
            rows.append([
                attempt["username"],
                attempt["lesson_title"],
                f"{attempt['score']}/{attempt['total']}",
                attempt["created_at"],
            ])
        self.make_table(self.table, ["Student", "Lesson", "Score", "Date (UTC)"], rows)
