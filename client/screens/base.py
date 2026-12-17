"""Базовый класс экрана: общие части, которые нужны всем экранам"""

import customtkinter as ctk

from client import theme


class BaseScreen(ctk.CTkFrame):
    """
    Экран это рамка (Frame), которая занимает всё окно
    App показывает один экран за раз: старый удаляется, новый создаётся
    """

    def __init__(self, app):
        super().__init__(app, fg_color="transparent")
        self.app = app

    def add_header(self, title, back=None):
        """
        Верхняя полоса экрана: кнопка "назад", заголовок,
        справа имя пользователя и кнопка выхода
        back - функция, которая вызывается кнопкой "назад" (или None)
        """
        header = ctk.CTkFrame(self, height=60, corner_radius=0)
        header.pack(fill="x")

        if back is not None:
            ctk.CTkButton(header, text="< Back", width=90, command=back).pack(
                side="left", padx=(15, 5), pady=12
            )

        ctk.CTkLabel(header, text=title, font=theme.heading_font()).pack(
            side="left", padx=15, pady=12
        )

        if self.app.conn.username is not None:
            ctk.CTkButton(
                header, text="Log out", width=90,
                fg_color=theme.DANGER, hover_color=theme.DANGER_HOVER,
                command=self.app.logout,
            ).pack(side="right", padx=15, pady=12)

            user_text = f"{self.app.conn.username} ({self.app.conn.role})"
            ctk.CTkLabel(header, text=user_text, text_color=theme.MUTED_TEXT).pack(
                side="right", padx=5
            )
        return header

    def add_status(self, parent=None, wraplength=700):
        """
        Строка для сообщений: ошибок, подсказок, "загрузка..."
        wraplength - ширина в пикселях, после которой текст переносится на новую строку
        """
        label = ctk.CTkLabel(parent or self, text="", wraplength=wraplength)
        label.pack(pady=5)
        return label

    def set_status(self, label, text, is_error=False):
        color = theme.ERROR_TEXT if is_error else theme.SUCCESS_TEXT
        label.configure(text=text, text_color=color)

    def make_table(self, parent, headers, rows):
        """
        Простая таблица из надписей в сетке (grid)
        headers - список заголовков, rows - список строк (каждая строка - список значений)
        """
        for col, name in enumerate(headers):
            ctk.CTkLabel(parent, text=name, font=theme.bold_font(), anchor="w").grid(
                row=0, column=col, sticky="w", padx=10, pady=(5, 10)
            )
            # колонки растягиваются одинаково
            parent.grid_columnconfigure(col, weight=1)

        for r, row in enumerate(rows, start=1):
            for col, value in enumerate(row):
                ctk.CTkLabel(parent, text=str(value), anchor="w").grid(
                    row=r, column=col, sticky="w", padx=10, pady=3
                )

        if not rows:
            ctk.CTkLabel(parent, text="No data yet", text_color=theme.MUTED_TEXT).grid(
                row=1, column=0, columnspan=len(headers), pady=20
            )


def shorten(text, max_len=70):
    """Обрезает длинный текст для списков"""
    text = text.replace("\n", " ")
    if len(text) <= max_len:
        return text
    return text[:max_len - 3] + "..."
