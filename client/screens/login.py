import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class LoginScreen(BaseScreen):

    def __init__(self, app, message=None):
        super().__init__(app)

        # карточка по центру экрана
        card = ctk.CTkFrame(self, fg_color=theme.CARD, corner_radius=15)
        card.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(card, text=theme.APP_NAME, font=theme.title_font()).pack(
            padx=60, pady=(40, 5)
        )
        ctk.CTkLabel(card, text="SQL Injection, XSS and password storage: lessons and quizzes",
                     text_color=theme.MUTED_TEXT).pack(pady=(0, 25))

        self.username = ctk.CTkEntry(card, width=300, placeholder_text="Username")
        self.username.pack(pady=6)
        # show="*" прячет символы пароля
        self.password = ctk.CTkEntry(card, width=300, placeholder_text="Password", show="*")
        self.password.pack(pady=6)

        self.login_button = ctk.CTkButton(card, text="Log in", width=300, command=self.login)
        self.login_button.pack(pady=(15, 5))

        self.status = self.add_status(card, wraplength=300)
        if message:
            self.set_status(self.status, message, is_error=True)

        ctk.CTkButton(
            card, text="Create a student account", width=300,
            fg_color="transparent", border_width=1, command=self.open_register,
        ).pack(pady=(5, 40))

        # Enter в любом поле = нажать "Log in"
        self.username.bind("<Return>", lambda event: self.login())
        self.password.bind("<Return>", lambda event: self.login())
        self.username.focus()

    def login(self):
        username = self.username.get().strip()
        password = self.password.get()
        if not username or not password:
            self.set_status(self.status, "Enter username and password", is_error=True)
            return

        # блокируем кнопку, чтобы не отправить запрос два раза
        self.login_button.configure(state="disabled")
        self.set_status(self.status, "Logging in...")
        self.app.run_request(
            "login",
            {"username": username, "password": password},
            on_success=self.on_login,
            on_error=self.on_error,
        )

    def on_login(self, data):
        self.app.show_home()

    def on_error(self, message):
        self.login_button.configure(state="normal")
        self.password.delete(0, "end")
        self.set_status(self.status, message, is_error=True)

    def open_register(self):
        from client.screens.register import RegisterScreen
        self.app.show(RegisterScreen)
