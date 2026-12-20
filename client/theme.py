"""
Цвета, шрифты и стили интерфейса в одном месте, чтобы все экраны выглядели одинаково

Стиль: светлый и спокойный. Белые карточки с тонкой серой рамкой на светло-сером фоне,
прямые углы, один акцентный цвет (тёмный сине-зелёный) для главных кнопок,
без градиентов и лишних цветов

Цвета всех стандартных виджетов (кнопки, поля ввода, прокрутка) заданы в файле
webshield_theme.json. Здесь только то, что экраны используют сами
"""

import os

import customtkinter as ctk

APP_NAME = "WebShield Academy"

THEME_FILE = os.path.join(os.path.dirname(__file__), "webshield_theme.json")

# ---------- цвета ----------

BACKGROUND = "#F4F5F7"     # фон окна
SURFACE = "#FFFFFF"        # карточки и шапка
BORDER = "#DDE1E6"         # тонкие рамки и разделители
BORDER_STRONG = "#B9C0C8"  # рамка второстепенных кнопок
HOVER = "#EBEEF1"          # наведение на второстепенную кнопку

TEXT = "#1B1F24"
MUTED_TEXT = "#5F6B7A"     # подписи и пояснения
ACCENT = "#0F6B5A"         # главный цвет: главные кнопки

SUCCESS_TEXT = "#16794C"
ERROR_TEXT = "#B42318"
DANGER = "#B42318"
DANGER_HOVER = "#FCEBEA"   # бледно-красный фон при наведении на "Delete"

# ---------- готовые стили ----------
# используются так: ctk.CTkFrame(parent, **theme.CARD_STYLE)
# ** раскрывает словарь в именованные параметры

# белая карточка с тонкой рамкой и прямыми углами
CARD_STYLE = {
    "fg_color": SURFACE,
    "corner_radius": 0,
    "border_width": 1,
    "border_color": BORDER,
}

# второстепенная кнопка: без заливки, с рамкой ("Back", "Edit", "Log out")
SECONDARY_BUTTON = {
    "fg_color": "transparent",
    "border_width": 1,
    "border_color": BORDER_STRONG,
    "text_color": TEXT,
    "hover_color": HOVER,
}

# кнопка удаления: красный текст и рамка, а не яркая красная заливка
DANGER_BUTTON = {
    "fg_color": "transparent",
    "border_width": 1,
    "border_color": DANGER,
    "text_color": DANGER,
    "hover_color": DANGER_HOVER,
}


def apply_theme():
    # приложение всегда светлое, тёмная тема ОС не влияет
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme(THEME_FILE)


# ---------- шрифты ----------
# шрифты создаются функциями: CTkFont можно создать только после окна
# семейство шрифта (Segoe UI на Windows) задано в webshield_theme.json

def title_font():
    return ctk.CTkFont(size=24, weight="bold")


def heading_font():
    return ctk.CTkFont(size=16, weight="bold")


def bold_font():
    return ctk.CTkFont(size=14, weight="bold")


def text_font():
    return ctk.CTkFont(size=14)


def small_font():
    return ctk.CTkFont(size=12)
