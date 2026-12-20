from tkinter import messagebox

import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class TeacherHomeScreen(BaseScreen):
    """Главный экран учителя: список уроков с кнопками управления"""

    def __init__(self, app):
        super().__init__(app)
        self.add_header("Teacher panel")

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=20, pady=(15, 0))
        ctk.CTkButton(toolbar, text="New lesson", command=self.new_lesson).pack(side="left")
        ctk.CTkButton(toolbar, text="Student results", command=self.open_results,
                      **theme.SECONDARY_BUTTON).pack(
            side="left", padx=10
        )

        self.status = self.add_status()
        self.list_frame = ctk.CTkScrollableFrame(self)
        self.list_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        self.load()

    def load(self):
        self.app.run_request("list_lessons", on_success=self.on_lessons)

    def on_lessons(self, data):
        # очищаем старый список перед тем, как нарисовать новый
        for widget in self.list_frame.winfo_children():
            widget.destroy()

        if not data["lessons"]:
            ctk.CTkLabel(self.list_frame, text="No lessons yet. Create the first one.",
                         text_color=theme.MUTED_TEXT).pack(pady=30)

        for lesson in data["lessons"]:
            self.add_lesson_row(lesson)

    def add_lesson_row(self, lesson):
        row = ctk.CTkFrame(self.list_frame, **theme.CARD_STYLE)
        row.pack(fill="x", pady=5, padx=5)

        text = f"{lesson['order_num']}. {lesson['title']}"
        ctk.CTkLabel(row, text=text, font=theme.bold_font(), anchor="w").pack(
            side="left", fill="x", expand=True, padx=15, pady=12
        )

        # кнопки справа налево: Delete, Questions, Edit
        ctk.CTkButton(
            row, text="Delete", width=80,
            **theme.DANGER_BUTTON,
            command=lambda: self.delete_lesson(lesson),
        ).pack(side="right", padx=(5, 15))
        ctk.CTkButton(
            row, text="Questions", width=100,
            command=lambda: self.open_questions(lesson), **theme.SECONDARY_BUTTON,
        ).pack(side="right", padx=5)
        ctk.CTkButton(
            row, text="Edit", width=80,
            command=lambda: self.edit_lesson(lesson["id"]), **theme.SECONDARY_BUTTON,
        ).pack(side="right", padx=5)

    def delete_lesson(self, lesson):
        # подтверждение: удаление урока удаляет и его вопросы, и попытки учеников
        sure = messagebox.askyesno(
            "Delete lesson",
            f"Delete '{lesson['title']}'?\nIts questions and student results will be deleted too.",
        )
        if not sure:
            return
        self.app.run_request(
            "delete_lesson", {"lesson_id": lesson["id"]},
            on_success=lambda data: self.load(),
        )

    def new_lesson(self):
        from client.screens.lesson_editor import LessonEditorScreen
        self.app.show(LessonEditorScreen, lesson_id=None)

    def edit_lesson(self, lesson_id):
        from client.screens.lesson_editor import LessonEditorScreen
        self.app.show(LessonEditorScreen, lesson_id=lesson_id)

    def open_questions(self, lesson):
        from client.screens.questions import QuestionsScreen
        self.app.show(QuestionsScreen, lesson_id=lesson["id"], lesson_title=lesson["title"])

    def open_results(self):
        from client.screens.results import ResultsScreen
        self.app.show(ResultsScreen)
