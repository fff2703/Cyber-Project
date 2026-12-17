from tkinter import messagebox

import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen, shorten


class QuestionsScreen(BaseScreen):
    """Список вопросов одного урока для учителя"""

    def __init__(self, app, lesson_id, lesson_title):
        super().__init__(app)
        self.lesson_id = lesson_id
        self.lesson_title = lesson_title
        self.add_header(f"Questions: {lesson_title}", back=self.app.show_home)

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=20, pady=(15, 0))
        ctk.CTkButton(toolbar, text="New question", command=lambda: self.open_editor(None)).pack(
            side="left"
        )

        self.list_frame = ctk.CTkScrollableFrame(self)
        self.list_frame.pack(fill="both", expand=True, padx=20, pady=15)

        self.load()

    def load(self):
        self.app.run_request("list_questions", {"lesson_id": self.lesson_id},
                             on_success=self.on_questions)

    def on_questions(self, data):
        for widget in self.list_frame.winfo_children():
            widget.destroy()

        if not data["questions"]:
            ctk.CTkLabel(self.list_frame, text="No questions yet",
                         text_color=theme.MUTED_TEXT).pack(pady=30)

        for number, question in enumerate(data["questions"], start=1):
            self.add_question_row(number, question)

    def add_question_row(self, number, question):
        row = ctk.CTkFrame(self.list_frame, fg_color=theme.CARD, corner_radius=10)
        row.pack(fill="x", pady=5, padx=5)

        kind = "Choice" if question["kind"] == "choice" else "Open"
        info = ctk.CTkFrame(row, fg_color="transparent")
        info.pack(side="left", fill="x", expand=True, padx=15, pady=10)
        ctk.CTkLabel(info, text=f"{number}. {shorten(question['text'])}",
                     font=theme.bold_font(), anchor="w").pack(fill="x")
        ctk.CTkLabel(info, text=f"{kind}    Answer: {shorten(question['correct_answer'], 60)}",
                     text_color=theme.MUTED_TEXT, anchor="w").pack(fill="x")

        ctk.CTkButton(
            row, text="Delete", width=80,
            fg_color=theme.DANGER, hover_color=theme.DANGER_HOVER,
            command=lambda: self.delete_question(question),
        ).pack(side="right", padx=(5, 15))
        ctk.CTkButton(
            row, text="Edit", width=80,
            command=lambda: self.open_editor(question),
        ).pack(side="right", padx=5)

    def delete_question(self, question):
        if not messagebox.askyesno("Delete question", f"Delete this question?\n\n{shorten(question['text'])}"):
            return
        self.app.run_request("delete_question", {"question_id": question["id"]},
                             on_success=lambda data: self.load())

    def open_editor(self, question):
        from client.screens.question_editor import QuestionEditorScreen
        self.app.show(QuestionEditorScreen, lesson_id=self.lesson_id,
                      lesson_title=self.lesson_title, question=question)
