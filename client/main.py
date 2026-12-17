"""
Точка входа клиента

Запуск из корня проекта:
    python -m client.main

Адрес сервера и путь к сертификату берутся из .env:
    HOST=127.0.0.1            (или IP компьютера с сервером)
    PORT=5555
    CERT_FILE=certs/server.crt (копия сертификата сервера)
"""

from client import theme
from client.app import App
from client.connection import ServerConnection
from common.config import Config


def main():
    config = Config()
    theme.apply_theme()
    conn = ServerConnection(config.host, config.port, config.cert_file)
    app = App(conn)
    app.show_login()
    # mainloop: окно работает, пока его не закроют
    app.mainloop()


if __name__ == "__main__":
    main()
