"""
Общие части экранов: как показать результаты тестов и AI-отзыв
Используются и на экране задачи ученика, и на экране сдачи у учителя
"""

import customtkinter as ctk

from client import theme

# сколько символов вывода показываем в карточке теста
SHOW_CHARS = 600

# понятные слова для статусов, которые присылает сервер
STATUS_TEXT = {
    "ok": "",
    "error": "the program stopped with an error",
    "timeout": "time limit: the program ran longer than 2 seconds",
    "crashed": "the program crashed or used too much memory or output",
}


def clear(frame):
    """Удаляет всё содержимое рамки перед тем, как нарисовать новое"""
    for widget in frame.winfo_children():
        widget.destroy()


def cut(text):
    if len(text) > SHOW_CHARS:
        return text[:SHOW_CHARS] + "\n..."
    return text


def add_text_block(parent, label, text, color=None):
    """Подпись и под ней текст моноширинным шрифтом (вход, вывод, ошибка)"""
    ctk.CTkLabel(parent, text=label, font=theme.small_font(), text_color=theme.MUTED_TEXT,
                 anchor="w").pack(fill="x", padx=12)
    shown = cut(text) if text else "(empty)"
    ctk.CTkLabel(parent, text=shown, font=theme.code_font(), anchor="w", justify="left",
                 wraplength=330, text_color=color or theme.TEXT).pack(fill="x", padx=12, pady=(0, 4))


def make_card(parent):
    """
    Белая карточка с рамкой и внутренняя рамка для содержимого
    Отступ внутренней рамки от краёв не даёт тексту закрыть рамку карточки
    """
    card = ctk.CTkFrame(parent, **theme.CARD_STYLE)
    card.pack(fill="x", pady=4, padx=4)
    inner = ctk.CTkFrame(card, fg_color="transparent")
    inner.pack(fill="x", padx=2, pady=(6, 8))
    return inner


def add_test_results(parent, tests):
    """Карточка на каждый тест: прошёл или нет, а у видимых ещё вход и вывод"""
    for test in tests:
        card = make_card(parent)

        kind = "Hidden test" if test["hidden"] else "Test"
        verdict = "passed" if test["passed"] else "failed"
        color = theme.SUCCESS_TEXT if test["passed"] else theme.ERROR_TEXT
        title = f"{kind} {test['n']}: {verdict}"
        if STATUS_TEXT.get(test["status"]):
            title += f" ({STATUS_TEXT[test['status']]})"
        ctk.CTkLabel(card, text=title, font=theme.bold_font(), text_color=color,
                     anchor="w", justify="left", wraplength=340).pack(fill="x", padx=12, pady=(0, 4))

        # у скрытого теста ученик видит только результат: входа и ответа сервер не присылает
        if "input" in test:
            add_text_block(card, "Input", test["input"])
            add_text_block(card, "Expected output", test["expected"])
            add_text_block(card, "Your output", test["stdout"])
            if test.get("stderr"):
                add_text_block(card, "Error", test["stderr"], color=theme.ERROR_TEXT)


def add_feedback(parent, feedback):
    """Карточка AI-отзыва: что работает, проблема, подсказка, стиль"""
    card = make_card(parent)
    ctk.CTkLabel(card, text="AI feedback", font=theme.bold_font(), text_color=theme.ACCENT,
                 anchor="w").pack(fill="x", padx=12, pady=(0, 2))

    parts = [("What works", "works"), ("Problem", "problem"), ("Hint", "hint"), ("Style", "style")]
    for label, key in parts:
        if feedback.get(key):
            ctk.CTkLabel(card, text=label, font=theme.small_bold_font(), text_color=theme.MUTED_TEXT,
                         anchor="w").pack(fill="x", padx=12, pady=(4, 0))
            ctk.CTkLabel(card, text=feedback[key], anchor="w", justify="left",
                         wraplength=340).pack(fill="x", padx=12)


def add_note(parent, title, text):
    """Простая карточка с заголовком и текстом (комментарий учителя, сообщения)"""
    card = make_card(parent)
    ctk.CTkLabel(card, text=title, font=theme.bold_font(), anchor="w").pack(fill="x", padx=12, pady=(0, 2))
    ctk.CTkLabel(card, text=text, anchor="w", justify="left", wraplength=340,
                 text_color=theme.MUTED_TEXT).pack(fill="x", padx=12)


def make_code_box(parent, height=200):
    """
    Поле для кода: моноширинный шрифт, Tab вставляет 4 пробела
    (обычный Tab в Tkinter вставляет символ табуляции, а в Python нужны пробелы)
    """
    box = ctk.CTkTextbox(parent, font=theme.code_font(), wrap="none", height=height, border_spacing=8)

    def insert_spaces(event):
        box.insert("insert", "    ")
        return "break"  # "break": Tkinter не вставит ещё и обычный Tab

    box.bind("<Tab>", insert_spaces)
    return box
