import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class LessonEditorScreen(BaseScreen):
    """
    Создание и редактирование урока
    lesson_id=None - новый урок, иначе - редактирование существующего
    """

    def __init__(self, app, lesson_id=None):
        super().__init__(app)
        self.lesson_id = lesson_id
        title = "New lesson" if lesson_id is None else "Edit lesson"
        self.add_header(title, back=self.app.show_home)

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=30, pady=15)
        # колонка 1 (поля ввода) растягивается по ширине
        form.grid_columnconfigure(1, weight=1)
        # строка 4 (текст урока) растягивается по высоте
        form.grid_rowconfigure(4, weight=1)

        ctk.CTkLabel(form, text="Title").grid(row=0, column=0, sticky="w", pady=5)
        self.title = ctk.CTkEntry(form)
        self.title.grid(row=0, column=1, sticky="ew", pady=5)

        ctk.CTkLabel(form, text="Topic").grid(row=1, column=0, sticky="w", pady=5)
        self.topic = ctk.CTkEntry(form, placeholder_text="for example: loops")
        self.topic.grid(row=1, column=1, sticky="ew", pady=5)

        ctk.CTkLabel(form, text="Order").grid(row=2, column=0, sticky="w", padx=(0, 15), pady=5)
        self.order = ctk.CTkEntry(form, width=80)
        self.order.grid(row=2, column=1, sticky="w", pady=5)
        self.order.insert(0, "1")

        ctk.CTkLabel(form, text="Video").grid(row=3, column=0, sticky="w", pady=5)
        self.video_url = ctk.CTkEntry(form, placeholder_text="https://... (optional)")
        self.video_url.grid(row=3, column=1, sticky="ew", pady=5)

        ctk.CTkLabel(form, text="Text").grid(row=4, column=0, sticky="nw", pady=5)
        # моноширинный шрифт: учитель видит примеры кода так же, как ученик
        self.content = ctk.CTkTextbox(form, wrap="word", font=theme.code_font())
        self.content.grid(row=4, column=1, sticky="nsew", pady=5)

        self.status = self.add_status()
        self.save_button = theme.button(self, text="Save", height=40, command=self.save)
        self.save_button.pack(pady=(0, 20))

        if lesson_id is not None:
            self.save_button.configure(state="disabled")
            self.app.run_request("get_lesson", {"lesson_id": lesson_id}, on_success=self.on_lesson)

    def on_lesson(self, data):
        """Заполняет форму данными существующего урока"""
        lesson = data["lesson"]
        self.title.insert(0, lesson["title"])
        self.topic.insert(0, lesson["topic"])
        self.order.delete(0, "end")
        self.order.insert(0, str(lesson["order_num"]))
        self.content.insert("1.0", lesson["content"])
        if lesson["video_url"]:
            self.video_url.insert(0, lesson["video_url"])
        self.save_button.configure(state="normal")

    def save(self):
        # номер урока должен быть числом: проверяем до отправки
        try:
            order_num = int(self.order.get())
        except ValueError:
            self.set_status(self.status, "Order must be a whole number", is_error=True)
            return

        data = {
            "title": self.title.get().strip(),
            "topic": self.topic.get().strip(),
            "content": self.content.get("1.0", "end-1c").strip(),
            "order_num": order_num,
            "video_url": self.video_url.get().strip(),
        }

        if self.lesson_id is None:
            cmd = "create_lesson"
        else:
            cmd = "update_lesson"
            data["lesson_id"] = self.lesson_id

        self.save_button.configure(state="disabled")
        self.app.run_request(
            cmd, data,
            on_success=lambda result: self.app.show_home(),
            on_error=self.on_error,
        )

    def on_error(self, message):
        self.save_button.configure(state="normal")
        self.set_status(self.status, message, is_error=True)
