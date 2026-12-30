import customtkinter as ctk

from client import theme

from client.screens.base import BaseScreen


class ProgressScreen(BaseScreen):
    """Таблица: лучший результат ученика по каждой задаче"""

    def __init__(self, app):
        super().__init__(app)
        self.add_header("My progress", back=self.app.show_home)

        self.table = ctk.CTkScrollableFrame(self, **theme.CARD_STYLE)
        self.table.pack(fill="both", expand=True, padx=20, pady=20)

        self.app.run_request("my_progress", on_success=self.on_progress)

    def on_progress(self, data):
        rows = []
        for row in data["results"]:
            done = "solved" if row["best_passed"] == row["total"] else ""
            rows.append([
                row["task_title"],
                f"{row['best_passed']}/{row['total']}",
                row["attempts"],
                done,
            ])
        self.make_table(self.table, ["Task", "Best result", "Attempts", ""], rows)
