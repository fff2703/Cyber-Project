import customtkinter as ctk

from client import theme
from client.screens.base import BaseScreen


class NoConnectionScreen(BaseScreen):
    """
    Показывается, когда нет связи с сервером
    cert_error=True - особый случай: сертификат сервера не прошёл проверку,
    это может быть подмена сервера (MITM), поэтому предупреждение серьёзнее
    """

    def __init__(self, app, message, cert_error=False):
        super().__init__(app)

        card = ctk.CTkFrame(self, fg_color=theme.CARD, corner_radius=15)
        card.place(relx=0.5, rely=0.5, anchor="center")

        if cert_error:
            title = "Security warning"
            text = ("The server certificate is not trusted.\n"
                    "Someone may be pretending to be the server.\n"
                    "Do not enter your password. Tell your teacher.")
            color = theme.ERROR_TEXT
        else:
            title = "No connection to the server"
            text = "Check that the server is running and try again."
            color = theme.MUTED_TEXT

        ctk.CTkLabel(card, text=title, font=theme.title_font(), text_color=color).pack(
            padx=60, pady=(40, 10)
        )
        ctk.CTkLabel(card, text=text, font=theme.text_font()).pack(padx=40, pady=5)
        ctk.CTkLabel(card, text=message, text_color=theme.MUTED_TEXT, wraplength=450).pack(
            padx=40, pady=(5, 20)
        )

        ctk.CTkButton(card, text="Try again", width=250, command=self.try_again).pack(
            pady=(0, 40)
        )

    def try_again(self):
        # следующий запрос сам переподключится;
        # если токен сохранился, сессия на сервере могла остаться живой
        if self.app.conn.token is not None:
            self.app.show_home()
        else:
            self.app.show_login()
