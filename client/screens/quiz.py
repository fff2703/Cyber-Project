import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class QuizScreen(BaseScreen):
    """
    Квиз по уроку: вопросы с вариантами (радиокнопки) и открытые (поле для текста)
    Проверку делает сервер, клиент только показывает результат
    """

    def __init__(self, app, lesson_id, title):
        super().__init__(app)
        self.lesson_id = lesson_id
        self.add_header(f"Quiz: {title}", back=self.app.show_home)

        self.score_label = ctk.CTkLabel(self, text="", font=theme.heading_font())
        self.score_label.pack(pady=(15, 0))

        self.list_frame = ctk.CTkScrollableFrame(self)
        self.list_frame.pack(fill="both", expand=True, padx=20, pady=10)

        self.submit_button = ctk.CTkButton(
            self, text="Submit answers", height=40, state="disabled", command=self.submit
        )
        self.submit_button.pack(pady=(0, 20))

        # id вопроса -> способ получить ответ ученика
        self.answer_getters = {}
        # id вопроса -> надпись под вопросом для результата
        self.result_labels = {}

        self.app.run_request("get_quiz", {"lesson_id": lesson_id}, on_success=self.on_quiz)

    def on_quiz(self, data):
        questions = data["questions"]
        if not questions:
            ctk.CTkLabel(self.list_frame, text="This lesson has no questions yet",
                         text_color=theme.MUTED_TEXT).pack(pady=30)
            return

        for number, question in enumerate(questions, start=1):
            self.add_question(number, question)
        self.submit_button.configure(state="normal")

    def add_question(self, number, question):
        card = ctk.CTkFrame(self.list_frame, fg_color=theme.CARD, corner_radius=10)
        card.pack(fill="x", pady=8, padx=5)

        ctk.CTkLabel(card, text=f"{number}. {question['text']}", font=theme.bold_font(),
                     anchor="w", justify="left", wraplength=800).pack(fill="x", padx=15, pady=(12, 6))

        if question["kind"] == "choice":
            # StringVar хранит выбранный вариант; "" = ничего не выбрано
            choice = ctk.StringVar(value="")
            for option in question["options"]:
                ctk.CTkRadioButton(card, text=option, variable=choice, value=option).pack(
                    anchor="w", padx=25, pady=3
                )
            self.answer_getters[question["id"]] = choice.get
        else:
            box = ctk.CTkTextbox(card, height=90, wrap="word")
            box.pack(fill="x", padx=15, pady=3)
            # "end-1c" = весь текст без последнего символа перевода строки
            self.answer_getters[question["id"]] = lambda box=box: box.get("1.0", "end-1c")

        result = ctk.CTkLabel(card, text="", anchor="w")
        result.pack(fill="x", padx=15, pady=(3, 10))
        self.result_labels[question["id"]] = result

    def submit(self):
        answers = {}
        for question_id, get_answer in self.answer_getters.items():
            answer = get_answer().strip()
            if answer:
                # ключи JSON всегда строки
                answers[str(question_id)] = answer

        self.submit_button.configure(state="disabled", text="Checking...")
        self.app.run_request(
            "submit_quiz",
            {"lesson_id": self.lesson_id, "answers": answers},
            on_success=self.on_result,
            on_error=self.on_error,
        )

    def on_result(self, data):
        for item in data["results"]:
            label = self.result_labels[item["question_id"]]
            if item["correct"] is True:
                label.configure(text="Correct", text_color=theme.SUCCESS_TEXT)
            elif item["correct"] is False:
                label.configure(text="Wrong", text_color=theme.ERROR_TEXT)
            elif item.get("ai"):
                # открытый вопрос, который проверил AI-тьютор
                ai = item["ai"]
                text = f"AI score: {ai['score']}/10. {ai['feedback']}"
                if ai["weak_topic"].lower() != "none":
                    text += f"\nReview: {ai['weak_topic']}"
                color = theme.SUCCESS_TEXT if ai["correct"] else theme.ERROR_TEXT
                label.configure(text=text, text_color=color, wraplength=650, justify="left")
            else:
                # AI выключен или не ответил: ответ всё равно сохранён
                label.configure(text="Answer saved. AI check is not available right now",
                                text_color=theme.MUTED_TEXT)

        score, total = data["score"], data["total"]
        color = theme.SUCCESS_TEXT if score == total else theme.ERROR_TEXT
        self.score_label.configure(text=f"Your score: {score}/{total}", text_color=color)
        self.submit_button.configure(text="Back to lessons", state="normal",
                                     command=self.app.show_home)

    def on_error(self, message):
        self.submit_button.configure(state="normal", text="Submit answers")
        self.score_label.configure(text=message, text_color=theme.ERROR_TEXT)
