from tkinter import messagebox

import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen
from client.screens import results_view

TESTS_MAX = 20  # столько же разрешает сервер


class TaskEditorScreen(BaseScreen):
    """
    Создание и редактирование задачи
    task_id=None - новая задача в уроке lesson_id, иначе - редактирование
    Слева условие и заготовка кода, справа тесты
    """

    def __init__(self, app, lesson_id, task_id=None):
        super().__init__(app)
        self.lesson_id = lesson_id
        self.task_id = task_id
        # каждая строка теста: словарь с полями ввода, см. add_test_row
        self.test_rows = []
        title = "New task" if task_id is None else "Edit task"
        self.add_header(title, back=self.back_to_lesson)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=15)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.build_left(body)
        self.build_right(body)

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=20, pady=(0, 15))
        self.save_button = theme.button(bottom, text="Save", width=120, command=self.save)
        self.save_button.pack(side="left")
        if task_id is not None:
            theme.button(bottom, text="Delete", width=100, command=self.delete,
                         **theme.DANGER_BUTTON).pack(side="left", padx=10)
        self.status = ctk.CTkLabel(bottom, text="", anchor="w")
        self.status.pack(side="left", padx=10)

        if task_id is None:
            self.add_test_row()
        else:
            self.save_button.configure(state="disabled")
            self.app.run_request("get_task", {"task_id": task_id}, on_success=self.on_task)

    # ---------- как выглядит экран ----------

    def build_left(self, body):
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        row = ctk.CTkFrame(left, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text="Title").pack(side="left")
        self.title = ctk.CTkEntry(row)
        self.title.pack(side="left", fill="x", expand=True, padx=10)
        ctk.CTkLabel(row, text="Order").pack(side="left")
        self.order = ctk.CTkEntry(row, width=60)
        self.order.pack(side="left", padx=(10, 0))
        self.order.insert(0, "1")

        self.add_label(left, "Statement")
        self.statement = ctk.CTkTextbox(left, font=theme.text_font(), wrap="word", height=150)
        self.statement.pack(fill="x")

        self.add_label(left, "Starter code (students see it in the editor)")
        self.starter = results_view.make_code_box(left, height=150)
        self.starter.pack(fill="both", expand=True)

    def build_right(self, body):
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")

        top = ctk.CTkFrame(right, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="Tests", font=theme.heading_font()).pack(side="left")
        self.add_test_button = theme.button(top, text="Add test", width=100, command=self.add_test_row,
                                            **theme.SECONDARY_BUTTON)
        self.add_test_button.pack(side="right")
        ctk.CTkLabel(right, text="Hidden tests: students only see passed or failed.",
                     font=theme.small_font(), text_color=theme.MUTED_TEXT, anchor="w").pack(fill="x")

        self.tests_frame = ctk.CTkScrollableFrame(right)
        self.tests_frame.pack(fill="both", expand=True, pady=(6, 0))

    def add_label(self, parent, text):
        ctk.CTkLabel(parent, text=text, font=theme.small_font(), text_color=theme.MUTED_TEXT,
                     anchor="w").pack(fill="x", pady=(10, 2))

    # ---------- тесты ----------

    def add_test_row(self, test=None):
        """Одна карточка теста: вход, ожидаемый вывод, галочка hidden, кнопка Remove"""
        if len(self.test_rows) >= TESTS_MAX:
            self.set_status(self.status, f"A task can have at most {TESTS_MAX} tests", is_error=True)
            return

        card = ctk.CTkFrame(self.tests_frame, **theme.CARD_STYLE)
        card.pack(fill="x", pady=4, padx=4)
        card.grid_columnconfigure(0, weight=1)
        card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(card, text="Input", font=theme.small_font(), text_color=theme.MUTED_TEXT).grid(
            row=0, column=0, sticky="w", padx=10, pady=(6, 0))
        ctk.CTkLabel(card, text="Expected output", font=theme.small_font(),
                     text_color=theme.MUTED_TEXT).grid(row=0, column=1, sticky="w", padx=10, pady=(6, 0))
        input_box = ctk.CTkTextbox(card, font=theme.code_font(), height=60)
        input_box.grid(row=1, column=0, sticky="ew", padx=(10, 5))
        expected_box = ctk.CTkTextbox(card, font=theme.code_font(), height=60)
        expected_box.grid(row=1, column=1, sticky="ew", padx=(5, 10))

        hidden = ctk.CTkCheckBox(card, text="hidden")
        hidden.grid(row=2, column=0, sticky="w", padx=10, pady=8)
        row = {"card": card, "input": input_box, "expected": expected_box, "hidden": hidden}
        theme.button(card, text="Remove", width=80, command=lambda: self.remove_test_row(row),
                     **theme.DANGER_BUTTON).grid(row=2, column=1, sticky="e", padx=10, pady=8)

        if test is not None:
            input_box.insert("1.0", test["input"])
            expected_box.insert("1.0", test["expected_output"])
            if test["is_hidden"]:
                hidden.select()
        self.test_rows.append(row)

    def remove_test_row(self, row):
        row["card"].destroy()
        self.test_rows.remove(row)

    def collect_tests(self):
        tests = []
        for row in self.test_rows:
            tests.append({
                "input": row["input"].get("1.0", "end-1c"),
                "expected_output": row["expected"].get("1.0", "end-1c"),
                # get() у галочки возвращает 1 или 0
                "is_hidden": row["hidden"].get() == 1,
            })
        return tests

    # ---------- данные с сервера ----------

    def on_task(self, data):
        task = data["task"]
        self.title.insert(0, task["title"])
        self.order.delete(0, "end")
        self.order.insert(0, str(task["order_num"]))
        self.statement.insert("1.0", task["statement"])
        self.starter.insert("1.0", task["starter_code"])
        for test in task["tests"]:
            self.add_test_row(test)
        self.save_button.configure(state="normal")

    def save(self):
        # номер задачи должен быть числом: проверяем до отправки
        try:
            order_num = int(self.order.get())
        except ValueError:
            self.set_status(self.status, "Order must be a whole number", is_error=True)
            return

        data = {
            "task_id": self.task_id,
            "lesson_id": self.lesson_id,
            "title": self.title.get().strip(),
            "statement": self.statement.get("1.0", "end-1c").strip(),
            "starter_code": self.starter.get("1.0", "end-1c"),
            "order_num": order_num,
            "tests": self.collect_tests(),
        }
        self.save_button.configure(state="disabled")
        self.app.run_request("save_task", data, on_success=lambda result: self.back_to_lesson(),
                             on_error=self.on_error)

    def delete(self):
        sure = messagebox.askyesno("Delete task", "Delete this task?\nAll student submissions for it "
                                                  "will be deleted too.")
        if not sure:
            return
        self.app.run_request("delete_task", {"task_id": self.task_id},
                             on_success=lambda result: self.back_to_lesson())

    def on_error(self, message):
        self.save_button.configure(state="normal")
        self.set_status(self.status, message, is_error=True)

    def back_to_lesson(self):
        from client.screens.lesson import LessonScreen
        self.app.show(LessonScreen, lesson_id=self.lesson_id)
