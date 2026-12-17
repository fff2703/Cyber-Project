"""
Главное окно приложения

Важное правило Tkinter: окно можно менять ТОЛЬКО из главного потока
Но запрос к серверу может идти долго, и если ждать его в главном потоке,
окно "зависнет" (не будет реагировать на клики)

Решение:
1. запрос выполняется в отдельном (фоновом) потоке
2. ответ кладётся в очередь (queue)
3. главный поток каждые 50 мс заглядывает в очередь и обновляет экран
"""

import queue
import ssl
import threading
import traceback
from tkinter import messagebox

import customtkinter as ctk

from client import theme
from client.connection import ConnectionLost

# как часто главный поток проверяет очередь ответов (миллисекунды)
POLL_MS = 50


class App(ctk.CTk):

    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        self.screen = None
        # номер текущего экрана, растёт при каждом переходе
        self.screen_number = 0
        # сюда фоновые потоки кладут ответы сервера
        self.responses = queue.Queue()

        self.title(theme.APP_NAME)
        self.geometry("1000x700")
        self.minsize(820, 580)
        # что делать при нажатии на крестик окна
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # запускаем периодическую проверку очереди
        self.after(POLL_MS, self._check_responses)

    # ---------- переключение экранов ----------

    def show(self, screen_class, **kwargs):
        """Удаляет текущий экран и показывает новый"""
        if self.screen is not None:
            self.screen.destroy()
        # номер меняем ДО создания экрана: экран сразу в конструкторе
        # отправляет запросы, и они должны принадлежать уже новому экрану
        self.screen_number += 1
        self.screen = screen_class(self, **kwargs)
        self.screen.pack(fill="both", expand=True)

    def show_login(self, message=None):
        # импорт внутри функции: экраны тоже обращаются к App,
        # так мы избегаем циклического импорта модулей
        from client.screens.login import LoginScreen
        self.show(LoginScreen, message=message)

    def show_home(self):
        """Главный экран зависит от роли пользователя"""
        if self.conn.role == "teacher":
            from client.screens.teacher_home import TeacherHomeScreen
            self.show(TeacherHomeScreen)
        else:
            from client.screens.student_home import StudentHomeScreen
            self.show(StudentHomeScreen)

    def logout(self):
        self.run_request("logout", on_success=lambda data: self.show_login())

    # ---------- запросы к серверу ----------

    def run_request(self, cmd, data=None, on_success=None, on_error=None):
        """
        Отправляет запрос в фоновом потоке и сразу возвращается
        on_success(data) - вызовется с данными ответа, если всё хорошо
        on_error(message) - вызовется с текстом ошибки (если не задана, покажется окно)
        """
        # запоминаем номер экрана: если пользователь уйдёт с него до ответа,
        # ответ уже некуда показывать
        screen = self.screen_number

        def worker():
            # этот код работает в фоновом потоке, окно здесь трогать нельзя
            try:
                response = self.conn.request(cmd, data)
            except ssl.SSLCertVerificationError:
                response = {"status": "error", "code": "CERT_ERROR",
                            "message": "Server certificate is not trusted"}
            except ConnectionLost as e:
                response = {"status": "error", "code": "CONNECTION_LOST", "message": str(e)}
            self.responses.put((screen, response, on_success, on_error))

        threading.Thread(target=worker, daemon=True).start()

    def _check_responses(self):
        """Работает в главном потоке: забирает ответы из очереди и показывает их"""
        try:
            while True:
                try:
                    screen, response, on_success, on_error = self.responses.get_nowait()
                except queue.Empty:
                    break
                self._handle_response(screen, response, on_success, on_error)
        except Exception:
            # ошибка в коде экрана не должна остановить проверку очереди
            traceback.print_exc()
        finally:
            # finally: следующая проверка планируется в любом случае
            self.after(POLL_MS, self._check_responses)

    def _handle_response(self, screen, response, on_success, on_error):
        if response["status"] == "ok":
            # пользователь уже на другом экране: старый ответ игнорируем
            if screen == self.screen_number and on_success is not None:
                on_success(response["data"])
            return

        code = response["code"]

        # общие ошибки обрабатываются здесь, одинаково для всех экранов
        if code == "SESSION_EXPIRED":
            self.show_login(message="Your session has ended (maybe you logged in "
                                    "from another place). Please log in again.")
        elif code == "CONNECTION_LOST":
            from client.screens.no_connection import NoConnectionScreen
            self.show(NoConnectionScreen, message=response["message"], cert_error=False)
        elif code == "CERT_ERROR":
            from client.screens.no_connection import NoConnectionScreen
            self.show(NoConnectionScreen, message=response["message"], cert_error=True)
        elif screen == self.screen_number:
            if on_error is not None:
                on_error(response["message"])
            else:
                messagebox.showerror("Error", response["message"])

    def on_close(self):
        self.conn.close()
        self.destroy()
