import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class RegisterScreen(BaseScreen):

    def __init__(self, app):
        super().__init__(app)

        card = ctk.CTkFrame(self, fg_color=theme.CARD, corner_radius=15)
        card.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(card, text="Create account", font=theme.title_font()).pack(
            padx=60, pady=(40, 5)
        )
        ctk.CTkLabel(
            card,
            text="Username: 3-20 English letters, digits or _\nPassword: 8-64 characters",
            text_color=theme.MUTED_TEXT,
        ).pack(pady=(0, 20))

        self.username = ctk.CTkEntry(card, width=300, placeholder_text="Username")
        self.username.pack(pady=6)
        self.password = ctk.CTkEntry(card, width=300, placeholder_text="Password", show="*")
        self.password.pack(pady=6)
        self.confirm = ctk.CTkEntry(card, width=300, placeholder_text="Repeat password", show="*")
        self.confirm.pack(pady=6)

        self.register_button = ctk.CTkButton(
            card, text="Create account", width=300, command=self.register
        )
        self.register_button.pack(pady=(15, 5))
        self.status = self.add_status(card, wraplength=300)

        ctk.CTkButton(
            card, text="Back to log in", width=300,
            fg_color="transparent", border_width=1,
            command=lambda: self.app.show_login(),
        ).pack(pady=(5, 40))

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
