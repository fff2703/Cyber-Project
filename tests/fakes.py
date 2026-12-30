"""
Подделки для тестов сервера

FakeRunner ведёт себя как RunnerClient, но без Docker и без сети:
код запускается прямо здесь через sandbox_main (обычный python в
отдельном процессе). Так тесты команд проверяют настоящие баллы
"""

import tempfile
import threading

from sandbox.sandbox_main import run_all
from server.runner_client import RunnerDown


class FakeRunner:

    def __init__(self):
        self.calls = []        # (code, inputs) каждого вызова
        self.down = False      # True: вести себя как упавший runner
        self.gate = None       # threading.Event: run ждёт его, чтобы проверка "висела"
        self.lock = threading.Lock()

    def run(self, code, inputs):
        with self.lock:
            self.calls.append((code, list(inputs)))
        if self.gate is not None:
            self.gate.wait(5)
        if self.down:
            raise RunnerDown("Runner is not available")
        if not inputs:
            return []
        with tempfile.TemporaryDirectory() as workdir:
            return run_all(code, inputs, workdir=workdir)
