import os

from dotenv import load_dotenv


class Config:
    """Все настройки проекта в одном месте, читаются из файла .env"""

    def __init__(self):
        # load_dotenv читает .env и кладёт значения в переменные окружения
        load_dotenv()

        # os.getenv(имя, значение_по_умолчанию)
        self.host = os.getenv("HOST", "127.0.0.1")
        self.port = int(os.getenv("PORT", "5555"))
        self.db_path = os.getenv("DB_PATH", "codecell.db")

        self.cert_file = os.getenv("CERT_FILE", "certs/server.crt")
        self.key_file = os.getenv("KEY_FILE", "certs/server.key")

        # секреты: значения по умолчанию нет специально,
        # чтобы они никогда не оказались в коде
        self.pepper = os.getenv("PEPPER", "")
        self.admin_username = os.getenv("ADMIN_USERNAME", "teacher")
        self.admin_password = os.getenv("ADMIN_PASSWORD", "")

        # пустая строка превращается в None: AI просто выключен
        self.llm_api_key = os.getenv("LLM_API_KEY") or None

        # runner: сервис, который запускает код учеников в песочнице
        self.runner_host = os.getenv("RUNNER_HOST", "127.0.0.1")
        self.runner_port = int(os.getenv("RUNNER_PORT", "6000"))
        # общий секрет сервера и runner, значения по умолчанию нет
        self.runner_token = os.getenv("RUNNER_TOKEN", "")
