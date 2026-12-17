"""
TCP-сервер с шифрованием TLS

Как он работает:
1. Главный поток ждёт новых клиентов (accept)
2. На каждого клиента запускается отдельный поток
3. В этом потоке: TLS handshake, потом обработка сообщений клиента
Так сервер обслуживает много клиентов одновременно,
и медленный клиент не мешает остальным
"""

import logging
import socket
import ssl
import threading

# время бездействия клиента, после которого соединение закрывается (секунды)
CLIENT_TIMEOUT = 300
# как часто главный цикл проверяет, не пора ли остановиться (секунды)
ACCEPT_TIMEOUT = 1.0

log = logging.getLogger("webshield.server")


class Server:

    def __init__(self, config, handler_factory):
        """
        handler_factory - функция или класс, который вызывается как
        handler_factory(sock, addr) и возвращает объект с методом run()
        Сервер не знает, что делает обработчик: он только принимает клиентов
        """
        self.host = config.host
        self.port = config.port
        self.handler_factory = handler_factory
        self.running = False
        self.listen_sock = None

        # настройки TLS для сервера
        self.tls_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        # старые версии SSL/TLS с известными уязвимостями запрещены
        self.tls_context.minimum_version = ssl.TLSVersion.TLSv1_2
        # сертификат (что показываем клиенту) и приватный ключ (доказывает, что он наш)
        self.tls_context.load_cert_chain(config.cert_file, config.key_file)

    def listen(self):
        """Открывает порт и начинает слушать"""
        self.listen_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # позволяет сразу перезапустить сервер на том же порту
        self.listen_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listen_sock.bind((self.host, self.port))
        self.listen_sock.listen()
        # если port был 0, система выбрала свободный порт: узнаём какой
        self.port = self.listen_sock.getsockname()[1]
        # accept не будет ждать вечно: раз в секунду проверяем self.running
        # (без этого Ctrl+C в Windows не останавливает сервер)
        self.listen_sock.settimeout(ACCEPT_TIMEOUT)
        self.running = True
        log.info("Server listening on %s:%s", self.host, self.port)

    def start(self):
        """Запускает сервер в текущем потоке, блокирует до остановки"""
        self.listen()
        self._accept_loop()

    def start_in_thread(self):
        """Запускает сервер в фоновом потоке (нужно для тестов)"""
        self.listen()
        thread = threading.Thread(target=self._accept_loop, daemon=True)
        thread.start()
        return thread

    def stop(self):
        self.running = False
        if self.listen_sock is not None:
            self.listen_sock.close()
        log.info("Server stopped")

    def _accept_loop(self):
        """Главный цикл: принимает клиентов и раздаёт их по потокам"""
        while self.running:
            try:
                conn, addr = self.listen_sock.accept()
            except socket.timeout:
                # за секунду никто не подключился, проверяем running и ждём дальше
                continue
            except OSError:
                # сокет закрыли в stop()
                break

            # daemon=True: потоки клиентов не мешают завершить программу
            thread = threading.Thread(
                target=self._serve_client, args=(conn, addr), daemon=True
            )
            thread.start()

    def _serve_client(self, conn, addr):
        """Работает в отдельном потоке: один поток = один клиент"""
        log.info("Client connected: %s:%s", addr[0], addr[1])
        tls_sock = None
        try:
            conn.settimeout(CLIENT_TIMEOUT)
            # TLS handshake: договариваемся о ключах шифрования
            # делаем его здесь, а не в главном цикле: клиент, который
            # подключился и молчит, блокирует только свой поток
            tls_sock = self.tls_context.wrap_socket(conn, server_side=True)

            handler = self.handler_factory(tls_sock, addr)
            handler.run()
        except ssl.SSLError as e:
            if tls_sock is None:
                # ошибка ещё на handshake: клиент без TLS или с неверными настройками
                log.warning("TLS handshake failed with %s: %s", addr[0], e)
            else:
                # handshake прошёл, но клиент оборвал зашифрованное соединение
                log.info("TLS connection with %s was broken: %s", addr[0], e)
        except (socket.timeout, ConnectionError, OSError) as e:
            log.info("Connection problem with %s: %s", addr[0], e)
        except Exception:
            # любая другая ошибка: пишем в лог, но сервер продолжает работать
            log.exception("Unexpected error with client %s", addr[0])
        finally:
            # закрываем соединение в любом случае
            if tls_sock is not None:
                tls_sock.close()
            else:
                conn.close()
            log.info("Client disconnected: %s:%s", addr[0], addr[1])
