import webbrowser

import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class LessonScreen(BaseScreen):
    """Текст урока, кнопка видео и список задач"""

    def __init__(self, app, lesson_id):
        super().__init__(app)
        self.lesson_id = lesson_id
        self.lesson = None
        self.add_header("Lesson", back=self.app.show_home)

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=30, pady=(20, 10))
        self.title_label = ctk.CTkLabel(top, text="Loading...", font=theme.title_font(), anchor="w")
        self.title_label.pack(side="left")
        # кнопка видео появится, только если у урока есть ссылка
        self.video_button = theme.button(top, text="Video", width=100, command=self.open_video,
                                         **theme.SECONDARY_BUTTON)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=30, pady=(0, 20))
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        # Textbox показывает текст как обычный текст: никакой HTML или код не выполняется
        # моноширинный шрифт: примеры кода в тексте урока стоят ровно
        self.content = ctk.CTkTextbox(body, font=theme.code_font(), wrap="word", border_spacing=14)
        self.content.grid(row=0, column=0, sticky="nsew", padx=(0, 15))

        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        tasks_title = ctk.CTkFrame(right, fg_color="transparent")
        tasks_title.pack(fill="x")
        ctk.CTkLabel(tasks_title, text="Tasks", font=theme.heading_font(), anchor="w").pack(side="left")
        if self.app.conn.role == "teacher":
            theme.button(tasks_title, text="New task", width=100,
                         command=lambda: self.open_editor(None)).pack(side="right")
        self.tasks_frame = ctk.CTkScrollableFrame(right)
        self.tasks_frame.pack(fill="both", expand=True, pady=(8, 0))

        self.app.run_request("get_lesson", {"lesson_id": lesson_id}, on_success=self.on_lesson)

    def on_lesson(self, data):
        self.lesson = data["lesson"]
        self.title_label.configure(text=self.lesson["title"])
        self.content.insert("1.0", self.lesson["content"])
        # только для чтения
        self.content.configure(state="disabled")

        # открываем в браузере только https: ссылки вида file:// или javascript: не пройдут
        if self.lesson["video_url"].startswith("https://"):
            self.video_button.pack(side="right")

        if not self.lesson["tasks"]:
            ctk.CTkLabel(self.tasks_frame, text="No tasks yet", text_color=theme.MUTED_TEXT).pack(pady=20)
        for task in self.lesson["tasks"]:
            self.add_task_row(task)

    def add_task_row(self, task):
        row = ctk.CTkFrame(self.tasks_frame, **theme.CARD_STYLE)
        row.pack(fill="x", pady=4, padx=4)
        ctk.CTkLabel(row, text=f"{task['order_num']}. {task['title']}", font=theme.bold_font(),
                     anchor="w").pack(side="left", fill="x", expand=True, padx=12, pady=10)

        if self.app.conn.role == "teacher":
            theme.button(row, text="Edit", width=70, **theme.SECONDARY_BUTTON,
                         command=lambda: self.open_editor(task["id"])).pack(side="right", padx=10)
        else:
            theme.button(row, text="Open", width=70,
                         command=lambda: self.open_task(task["id"])).pack(side="right", padx=10)

    def open_video(self):
        webbrowser.open(self.lesson["video_url"])

    def open_task(self, task_id):
        from client.screens.task import TaskScreen
        self.app.show(TaskScreen, task_id=task_id)

    def open_editor(self, task_id):
        from client.screens.task_editor import TaskEditorScreen
        self.app.show(TaskEditorScreen, lesson_id=self.lesson_id, task_id=task_id)
