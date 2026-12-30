"""
Цвета, шрифты и стили интерфейса в одном месте, чтобы все экраны выглядели одинаково

Стиль: светлый и спокойный. Белые карточки с тонкой серой рамкой на светло-сером фоне,
прямые углы у карточек, слегка скруглённые кнопки, один акцентный цвет (тёмный сине-зелёный) для главных кнопок,
без градиентов и лишних цветов

Цвета всех стандартных виджетов (кнопки, поля ввода, прокрутка) заданы в файле
webshield_theme.json. Здесь только то, что экраны используют сами
"""

import os
import sys

import customtkinter as ctk
from PIL import Image

APP_NAME = "WebShield Academy"

THEME_FILE = os.path.join(os.path.dirname(__file__), "webshield_theme.json")

# шрифт заголовков и кнопок лежит в проекте, ставить его в систему не нужно
# лицензия SIL Open Font License, текст в client/fonts/OFL.txt
HEADING_FONT_FILE = os.path.join(os.path.dirname(__file__), "fonts", "SpaceGrotesk-Bold.ttf")
HEADING_FAMILY = "Space Grotesk"

# логотип: контур щита с буквой W (рисует tools/make_logo.py)
LOGO_FILE = os.path.join(os.path.dirname(__file__), "assets", "logo.png")

# ---------- цвета ----------

BACKGROUND = "#F4F5F7"     # фон окна
SURFACE = "#FFFFFF"        # карточки и шапка
BORDER = "#C5CBD3"         # рамки карточек и разделители
BORDER_STRONG = "#9AA3AE"  # рамки полей ввода и второстепенных кнопок
HOVER = "#EBEEF1"          # наведение на второстепенную кнопку

TEXT = "#1B1F24"
MUTED_TEXT = "#5F6B7A"     # подписи и пояснения
ACCENT = "#0F6B5A"         # главный цвет: логотип, главные кнопки, метки тем
ACCENT_SOFT = "#E2F0EC"    # бледный фон для метки темы урока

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


def logo_image(size):
    """
    Логотип нужного размера в пикселях для CTkLabel(image=...)
    Картинка 256x256, CTkImage сам уменьшает её до size x size
    """
    picture = Image.open(LOGO_FILE)
    return ctk.CTkImage(light_image=picture, size=(size, size))


def button(parent, **kwargs):
    """
    Кнопка со шрифтом заголовков
    Используется вместо ctk.CTkButton: theme.button(card, text="Save", command=...)
    """
    kwargs.setdefault("font", button_font())
    return ctk.CTkButton(parent, **kwargs)


def apply_theme():
    # приложение всегда светлое, тёмная тема ОС не влияет
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme(THEME_FILE)
    # подгружаем шрифт из файла только для этой программы
    # если не получилось (например, на macOS), Tkinter молча возьмёт системный шрифт
    ctk.FontManager.load_font(HEADING_FONT_FILE)


# ---------- шрифты ----------
# шрифты создаются функциями: CTkFont можно создать только после окна
# заголовки, названия и кнопки: Space Grotesk
# обычный текст: системный шрифт из webshield_theme.json (Segoe UI на Windows)

def title_font():
    return ctk.CTkFont(family=HEADING_FAMILY, size=26, weight="bold")


def heading_font():
    return ctk.CTkFont(family=HEADING_FAMILY, size=17, weight="bold")


def bold_font():
    return ctk.CTkFont(family=HEADING_FAMILY, size=15, weight="bold")


def button_font():
    return ctk.CTkFont(family=HEADING_FAMILY, size=13, weight="bold")


def small_bold_font():
    return ctk.CTkFont(family=HEADING_FAMILY, size=11, weight="bold")


def text_font():
    return ctk.CTkFont(size=14)


def small_font():
    return ctk.CTkFont(size=12)


def code_font():
    """Моноширинный шрифт для кода: все буквы одной ширины, отступы видны ровно"""
    if sys.platform == "win32":
        family = "Consolas"
    elif sys.platform == "darwin":
        family = "Menlo"
    else:
        family = "DejaVu Sans Mono"
    return ctk.CTkFont(family=family, size=13)
