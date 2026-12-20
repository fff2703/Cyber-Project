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
        # белая полоса шапки и тонкая линия под ней
        header = ctk.CTkFrame(self, height=56, corner_radius=0, fg_color=theme.SURFACE)
        header.pack(fill="x")
        ctk.CTkFrame(self, height=1, corner_radius=0, fg_color=theme.BORDER).pack(fill="x")

        if back is not None:
            theme.button(header, text="< Back", width=80, command=back,
                          **theme.SECONDARY_BUTTON).pack(side="left", padx=(20, 0), pady=12)

        ctk.CTkLabel(header, text=title, font=theme.heading_font()).pack(
            side="left", padx=20, pady=12
        )

        # логотип в правом верхнем углу: значок и название
        # side="right" ставит элементы справа налево, поэтому логотип идёт первым
        ctk.CTkLabel(
            header, text=" WebShield", image=theme.logo_image(30),
            compound="left", font=theme.heading_font(),
        ).pack(side="right", padx=(10, 20), pady=12)

        if self.app.conn.username is not None:
            theme.button(
                header, text="Log out", width=80, command=self.app.logout,
                **theme.SECONDARY_BUTTON,
            ).pack(side="right", padx=10, pady=12)

            user_text = f"{self.app.conn.username}  ·  {self.app.conn.role}"
            ctk.CTkLabel(header, text=user_text, text_color=theme.MUTED_TEXT).pack(
                side="right", padx=5
            )
        return header

    def add_field(self, parent, label, show=None, width=300):
        """
        Подпись и поле ввода под ней, всё выровнено по левому краю
        show="*" прячет вводимые символы (для пароля)
        Возвращает поле ввода, из которого потом читают .get()
        """
        ctk.CTkLabel(parent, text=label, font=theme.small_font(),
                     text_color=theme.MUTED_TEXT, anchor="w").pack(fill="x", padx=40, pady=(10, 2))
        entry = ctk.CTkEntry(parent, width=width, height=34, show=show)
        entry.pack(padx=40)
        return entry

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
        # строка заголовков: серый текст
        for col, name in enumerate(headers):
            ctk.CTkLabel(parent, text=name, font=theme.small_font(),
                         text_color=theme.MUTED_TEXT, anchor="w").grid(
                row=0, column=col, sticky="w", padx=15, pady=(10, 6)
            )
            # колонки растягиваются одинаково
            parent.grid_columnconfigure(col, weight=1)

        # тонкая линия под заголовками на всю ширину таблицы
        ctk.CTkFrame(parent, height=1, corner_radius=0, fg_color=theme.BORDER).grid(
            row=1, column=0, columnspan=len(headers), sticky="ew"
        )

        for r, row in enumerate(rows, start=2):
            for col, value in enumerate(row):
                ctk.CTkLabel(parent, text=str(value), anchor="w").grid(
                    row=r, column=col, sticky="w", padx=15, pady=4
                )

        if not rows:
            ctk.CTkLabel(parent, text="No data yet", text_color=theme.MUTED_TEXT).grid(
                row=2, column=0, columnspan=len(headers), pady=20
            )


def shorten(text, max_len=70):
    """Обрезает длинный текст для списков"""
    text = text.replace("\n", " ")
    if len(text) <= max_len:
        return text
    return text[:max_len - 3] + "..."
