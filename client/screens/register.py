import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class RegisterScreen(BaseScreen):

    def __init__(self, app):
        super().__init__(app)

        card = ctk.CTkFrame(self, **theme.CARD_STYLE)
        card.place(relx=0.5, rely=0.5, anchor="center")
        theme.add_accent_strip(card)

        ctk.CTkLabel(card, text="Create account", font=theme.title_font(), anchor="w").pack(
            fill="x", padx=40, pady=(36, 2)
        )
        ctk.CTkLabel(
            card,
            text="Username: 3-20 English letters, digits or _\nPassword: 8-64 characters",
            text_color=theme.MUTED_TEXT, anchor="w", justify="left",
        ).pack(fill="x", padx=40, pady=(0, 10))

        self.username = self.add_field(card, "Username")
        self.password = self.add_field(card, "Password", show="*")
        self.confirm = self.add_field(card, "Repeat password", show="*")

        self.register_button = theme.button(
            card, text="Create account", width=300, height=36, command=self.register
        )
        self.register_button.pack(padx=40, pady=(22, 5))
        self.status = self.add_status(card, wraplength=300)

        theme.button(
            card, text="Back to log in", width=300, height=36,
            **theme.SECONDARY_BUTTON,
            command=lambda: self.app.show_login(),
        ).pack(padx=40, pady=(5, 36))

        self.confirm.bind("<Return>", lambda event: self.register())
        self.username.focus()

    def register(self):
        username = self.username.get().strip()
        password = self.password.get()

        # эта проверка только для удобства пользователя,
        # настоящая проверка всё равно делается на сервере
        if password != self.confirm.get():
            self.set_status(self.status, "Passwords do not match", is_error=True)
            return

        self.register_button.configure(state="disabled")
        self.app.run_request(
            "register",
            {"username": username, "password": password},
            on_success=self.on_registered,
            on_error=self.on_error,
        )

    def on_registered(self, data):
        # имя берём ДО перехода: show_login удалит этот экран вместе с полями
        username = self.username.get().strip()
        self.app.show_login()
        # сообщение об успехе показываем на экране входа зелёным
        login_screen = self.app.screen
        login_screen.set_status(login_screen.status, "Account created. You can log in now.")
        login_screen.username.insert(0, username)
        login_screen.password.focus()

    def on_error(self, message):
        self.register_button.configure(state="normal")
        self.set_status(self.status, message, is_error=True)
