"""
Точка входа сервера

Запуск из корня проекта:
    python -m server.main
"""

import logging
import os
import sys

from common.config import Config
from server.auth import AuthManager
from server.client_handler import ClientHandler
from server.database import Database
from server.seed import seed
from server.server import Server
from server.sessions import SessionManager

LOG_FILE = "logs/server.log"


def setup_logging():
    """Логи пишутся и в файл logs/server.log, и в консоль"""
    os.makedirs("logs", exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def main():
    setup_logging()
    log = logging.getLogger("webshield.main")
    config = Config()

    # без сертификата TLS не заработает: подсказываем, что делать
    if not os.path.exists(config.cert_file) or not os.path.exists(config.key_file):
        log.error("Certificate not found. Run first: python -m tools.gen_cert")
        sys.exit(1)

    db = Database(config.db_path)
    db.init_schema()

    try:
        auth = AuthManager(db, config.pepper)
        seed(db, auth, config)
    except ValueError as e:
        # нет PEPPER или ADMIN_PASSWORD в .env
        log.error("Configuration error: %s", e)
        sys.exit(1)

    # один SessionManager на весь сервер: его делят все потоки клиентов
    sessions = SessionManager()

    def make_handler(sock, addr):
        """Сервер вызывает эту функцию для каждого нового клиента"""
        return ClientHandler(sock, addr, db, auth, sessions)

    server = Server(config, make_handler)
    try:
        server.start()
    except KeyboardInterrupt:
        # Ctrl+C в консоли
        server.stop()


if __name__ == "__main__":
    main()
