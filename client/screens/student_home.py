import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class StudentHomeScreen(BaseScreen):
    """Главный экран ученика: карточки уроков с лучшим результатом"""

    def __init__(self, app):
        super().__init__(app)
        self.add_header("My lessons")

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=20, pady=(15, 0))
        theme.button(toolbar, text="My progress", command=self.open_progress,
                      **theme.SECONDARY_BUTTON).pack(side="left")

        self.status = self.add_status()
        self.list_frame = ctk.CTkScrollableFrame(self)
        self.list_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        self.lessons = []
        self.set_status(self.status, "Loading...")
        # два запроса по очереди: сначала уроки, потом мои попытки
        self.app.run_request("list_lessons", on_success=self.on_lessons)

    def on_lessons(self, data):
        self.lessons = data["lessons"]
        self.app.run_request("my_progress", on_success=self.on_progress)

    def on_progress(self, data):
        self.status.configure(text="")

        # лучший результат по каждому уроку: lesson_id -> (score, total)
        best = {}
        for attempt in data["attempts"]:
            lesson_id = attempt["lesson_id"]
            if lesson_id not in best or attempt["score"] > best[lesson_id][0]:
                best[lesson_id] = (attempt["score"], attempt["total"])

        if not self.lessons:
            ctk.CTkLabel(self.list_frame, text="No lessons yet",
                         text_color=theme.MUTED_TEXT).pack(pady=30)

        for lesson in self.lessons:
            self.add_lesson_card(lesson, best.get(lesson["id"]))

    def add_lesson_card(self, lesson, best_result):
        card = ctk.CTkFrame(self.list_frame, **theme.CARD_STYLE)
        card.pack(fill="x", pady=6, padx=5)

        info = ctk.CTkFrame(card, fg_color="transparent")
        info.pack(side="left", fill="x", expand=True, padx=15, pady=12)
        ctk.CTkLabel(info, text=lesson["title"], font=theme.heading_font(), anchor="w").pack(fill="x")

        # строка под названием: метка темы и результат своим цветом
        meta = ctk.CTkFrame(info, fg_color="transparent")
        meta.pack(fill="x")
        # метка темы: короткое слово большими буквами на бледно-зелёном фоне
        ctk.CTkLabel(meta, text=lesson["topic"].upper(), font=theme.small_bold_font(),
                     text_color=theme.ACCENT, fg_color=theme.ACCENT_SOFT,
                     corner_radius=3, height=22).pack(side="left", ipadx=6)

        if best_result is None:
            result_text, color = "Not taken yet", theme.MUTED_TEXT
        else:
            score, total = best_result
            result_text = f"Best result: {score}/{total}"
            color = theme.SUCCESS_TEXT if score == total else theme.ERROR_TEXT
        ctk.CTkLabel(meta, text=result_text, text_color=color).pack(side="left", padx=20)

        theme.button(
            card, text="Open", width=100,
            # lesson_id=lesson["id"] фиксирует id именно этого урока для кнопки
            command=lambda lesson_id=lesson["id"]: self.open_lesson(lesson_id),
        ).pack(side="right", padx=15)

    def open_lesson(self, lesson_id):
        from client.screens.lesson import LessonScreen
        self.app.show(LessonScreen, lesson_id=lesson_id)

    def open_progress(self):
        from client.screens.progress import ProgressScreen
        self.app.show(ProgressScreen)
