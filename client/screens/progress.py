import customtkinter as ctk

from client import theme

from client.screens.base import BaseScreen


class ProgressScreen(BaseScreen):
    """Таблица всех попыток ученика"""

    def __init__(self, app):
        super().__init__(app)
        self.add_header("My progress", back=self.app.show_home)

        self.table = ctk.CTkScrollableFrame(self, **theme.CARD_STYLE)
        self.table.pack(fill="both", expand=True, padx=20, pady=20)

        self.app.run_request("my_progress", on_success=self.on_progress)

    def on_progress(self, data):
        rows = []
        # reversed: новые попытки сверху
        for attempt in reversed(data["attempts"]):
            rows.append([
                attempt["lesson_title"],
                f"{attempt['score']}/{attempt['total']}",
                attempt["created_at"],
            ])
        self.make_table(self.table, ["Lesson", "Score", "Date (UTC)"], rows)
