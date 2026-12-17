"""Цвета и шрифты интерфейса в одном месте, чтобы все экраны выглядели одинаково"""

import customtkinter as ctk

APP_NAME = "WebShield Academy"

# цвета (одна строка = цвет для тёмной темы,
# кортеж (светлая, тёмная) = свой цвет для каждой темы)
ACCENT = "#1f6aa5"
CORRECT = "#2e7d32"
WRONG = "#c62828"
NEUTRAL = "#6d6d6d"
DANGER = "#b23b3b"
DANGER_HOVER = "#8e2f2f"
ERROR_TEXT = "#ff6b6b"
SUCCESS_TEXT = "#66bb6a"
MUTED_TEXT = "#9e9e9e"
CARD = ("#e6e6e6", "#2b2b2b")


def apply_theme():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")


# шрифты создаются функциями: CTkFont можно создать только после окна
def title_font():
    return ctk.CTkFont(size=26, weight="bold")


def heading_font():
    return ctk.CTkFont(size=18, weight="bold")


def bold_font():
    return ctk.CTkFont(size=14, weight="bold")


def text_font():
    return ctk.CTkFont(size=14)
