import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class LessonScreen(BaseScreen):
    """Текст урока и кнопка перехода к квизу"""

    def __init__(self, app, lesson_id):
        super().__init__(app)
        self.lesson_id = lesson_id
        self.lesson = None
        self.header = self.add_header("Lesson", back=self.app.show_home)

        self.title_label = ctk.CTkLabel(self, text="Loading...", font=theme.title_font(), anchor="w")
        self.title_label.pack(fill="x", padx=30, pady=(20, 10))

        # Textbox показывает текст как обычный текст: никакой HTML или код не выполняется
        # border_spacing - отступ текста от рамки
        self.content = ctk.CTkTextbox(self, font=theme.text_font(), wrap="word", border_spacing=14)
        self.content.pack(fill="both", expand=True, padx=30, pady=10)

        self.quiz_button = ctk.CTkButton(
            self, text="Take the quiz", height=40, state="disabled", command=self.open_quiz
        )
        self.quiz_button.pack(pady=(5, 25))

        self.app.run_request("get_lesson", {"lesson_id": lesson_id}, on_success=self.on_lesson)

    def on_lesson(self, data):
        self.lesson = data["lesson"]
        self.title_label.configure(text=self.lesson["title"])
        self.content.insert("1.0", self.lesson["content"])
        # только для чтения
        self.content.configure(state="disabled")
        # учитель тоже может открыть урок, но квиз проходят только ученики
        if self.app.conn.role == "student":
            self.quiz_button.configure(state="normal")

    def open_quiz(self):
        from client.screens.quiz import QuizScreen
        self.app.show(QuizScreen, lesson_id=self.lesson_id, title=self.lesson["title"])
