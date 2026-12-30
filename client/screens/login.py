import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class LoginScreen(BaseScreen):

    def __init__(self, app, message=None):
        super().__init__(app)

        # карточка по центру экрана
        card = ctk.CTkFrame(self, **theme.CARD_STYLE)
        card.place(relx=0.5, rely=0.5, anchor="center")

        # заголовок и подзаголовок выровнены по левому краю, как текст в документе
        ctk.CTkLabel(card, text=" " + theme.APP_NAME, image=theme.logo_image(40), compound="left",
                     font=theme.title_font(), anchor="w").pack(
            fill="x", padx=40, pady=(36, 2)
        )
        ctk.CTkLabel(card, text="Learn Python by writing real code",
                     text_color=theme.MUTED_TEXT, anchor="w").pack(fill="x", padx=40, pady=(0, 14))

        self.username = self.add_field(card, "Username")
        self.password = self.add_field(card, "Password", show="*")

        self.login_button = theme.button(card, text="Log in", width=300, height=36, command=self.login)
        self.login_button.pack(padx=40, pady=(22, 5))

        self.status = self.add_status(card, wraplength=300)
        if message:
            self.set_status(self.status, message, is_error=True)

        theme.button(
            card, text="Create a student account", width=300, height=36,
            command=self.open_register, **theme.SECONDARY_BUTTON,
        ).pack(padx=40, pady=(5, 36))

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
