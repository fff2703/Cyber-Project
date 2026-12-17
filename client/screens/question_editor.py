import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen

MAX_OPTIONS = 4


class QuestionEditorScreen(BaseScreen):
    """
    Создание и редактирование вопроса
    question=None - новый вопрос, иначе словарь вопроса из list_questions
    Тип вопроса выбирается только при создании, потом его менять нельзя
    """

    def __init__(self, app, lesson_id, lesson_title, question=None):
        super().__init__(app)
        self.lesson_id = lesson_id
        self.lesson_title = lesson_title
        self.question = question
        title = "New question" if question is None else "Edit question"
        self.add_header(f"{title}: {lesson_title}", back=self.go_back)

        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=30, pady=10)

        # тип вопроса: два переключателя в одной кнопке
        ctk.CTkLabel(body, text="Question type", font=theme.bold_font()).pack(anchor="w", pady=(5, 3))
        self.kind = ctk.CTkSegmentedButton(
            body, values=["choice", "open"], command=self.on_kind_change
        )
        self.kind.pack(anchor="w")

        ctk.CTkLabel(body, text="Question text", font=theme.bold_font()).pack(anchor="w", pady=(15, 3))
        self.text = ctk.CTkTextbox(body, height=80, wrap="word")
        self.text.pack(fill="x")

        # блок для вопроса с вариантами
        self.choice_frame = ctk.CTkFrame(body, fg_color="transparent")
        ctk.CTkLabel(self.choice_frame, text="Options (mark the correct one)",
                     font=theme.bold_font()).pack(anchor="w", pady=(15, 3))
        # номер правильного варианта: "0", "1", "2" или "3"
        self.correct_index = ctk.StringVar(value="0")
        self.option_entries = []
        for i in range(MAX_OPTIONS):
            row = ctk.CTkFrame(self.choice_frame, fg_color="transparent")
            row.pack(fill="x", pady=3)
            ctk.CTkRadioButton(row, text="", width=30, variable=self.correct_index,
                               value=str(i)).pack(side="left")
            placeholder = f"Option {i + 1}" + (" (optional)" if i >= 2 else "")
            entry = ctk.CTkEntry(row, placeholder_text=placeholder)
            entry.pack(side="left", fill="x", expand=True)
            self.option_entries.append(entry)

        # блок для открытого вопроса
        self.open_frame = ctk.CTkFrame(body, fg_color="transparent")
        ctk.CTkLabel(self.open_frame, text="Reference answer (used to check student answers)",
                     font=theme.bold_font()).pack(anchor="w", pady=(15, 3))
        self.reference = ctk.CTkTextbox(self.open_frame, height=100, wrap="word")
        self.reference.pack(fill="x")

        self.status = self.add_status()
        self.save_button = ctk.CTkButton(self, text="Save", height=40, command=self.save)
        self.save_button.pack(pady=(0, 20))

        if question is None:
            self.kind.set("choice")
        else:
            self.fill_form(question)
            # у существующего вопроса тип не меняется
            self.kind.configure(state="disabled")
        self.on_kind_change(self.kind.get())

    def fill_form(self, q):
        self.kind.set(q["kind"])
        self.text.insert("1.0", q["text"])
        if q["kind"] == "choice":
            for i, option in enumerate(q["options"]):
                self.option_entries[i].insert(0, option)
                if option == q["correct_answer"]:
                    self.correct_index.set(str(i))
        else:
            self.reference.insert("1.0", q["correct_answer"])

    def on_kind_change(self, kind):
        """Показывает нужный блок: варианты или эталонный ответ"""
        if kind == "choice":
            self.open_frame.pack_forget()
            self.choice_frame.pack(fill="x")
        else:
            self.choice_frame.pack_forget()
            self.open_frame.pack(fill="x")

    def collect_data(self):
        """Собирает данные формы в словарь для сервера, при ошибке возвращает None"""
        kind = self.kind.get()
        data = {"text": self.text.get("1.0", "end-1c").strip()}

        if kind == "choice":
            options = []
            correct = None
            for i, entry in enumerate(self.option_entries):
                value = entry.get().strip()
                if not value:
                    continue  # пустые варианты просто пропускаем
                options.append(value)
                if str(i) == self.correct_index.get():
                    correct = value
            if correct is None:
                self.set_status(self.status, "The option marked as correct is empty", is_error=True)
                return None
            data["options"] = options
            data["correct_answer"] = correct
        else:
            data["options"] = None
            data["correct_answer"] = self.reference.get("1.0", "end-1c").strip()
        return data

    def save(self):
        data = self.collect_data()
        if data is None:
            return

        if self.question is None:
            cmd = "create_question"
            data["lesson_id"] = self.lesson_id
            data["kind"] = self.kind.get()
        else:
            cmd = "update_question"
            data["question_id"] = self.question["id"]

        self.save_button.configure(state="disabled")
        self.app.run_request(cmd, data, on_success=lambda result: self.go_back(),
                             on_error=self.on_error)

    def on_error(self, message):
        self.save_button.configure(state="normal")
        self.set_status(self.status, message, is_error=True)

    def go_back(self):
        from client.screens.questions import QuestionsScreen
        self.app.show(QuestionsScreen, lesson_id=self.lesson_id, lesson_title=self.lesson_title)
