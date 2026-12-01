"""Shared CDP transport for isolated browser checks; not a standalone suite."""
import json
import os
import socket
import subprocess
import time


def stop_browser(process):
    """Stop only the browser process tree started by this harness."""
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            process.kill()
        process.wait(timeout=10)


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def wait_for_devtools_port(profile, process, timeout=15):
    """Wait for Chrome's port file, including partial writes and startup failures."""
    active = profile / 'DevToolsActivePort'
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        code = process.poll()
        if code is not None:
            raise RuntimeError(f'Chrome exited with code {code} before DevTools was ready. '
                               'See Chrome stderr in the browser check log.')
        try:
            port = int(active.read_text(encoding='utf-8').splitlines()[0])
            if 0 < port < 65536:
                return port
        except (OSError, IndexError, ValueError):
            pass
        time.sleep(.1)
    raise TimeoutError(f'Chrome did not create a valid DevToolsActivePort within {timeout}s. '
                       'See Chrome stderr in the browser check log.')


class Browser:
    def __init__(self, ws):
        self.ws = ws
        self.sequence = 0

    def call(self, method, params=None):
        self.sequence += 1
        sequence = self.sequence
        self.ws.send(json.dumps(dict(id=sequence, method=method, params=params or {})))
        while True:
            result = json.loads(self.ws.recv())
            if result.get('id') == sequence:
                if 'error' in result:
                    raise RuntimeError(result['error'])
                return result.get('result', {})

    def evaluate(self, expression):
        result = self.call('Runtime.evaluate', dict(expression=expression, returnByValue=True, awaitPromise=True))
        if 'exceptionDetails' in result:
            raise AssertionError(result['exceptionDetails'])
        return result['result'].get('value')

    def wait(self, expression):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if self.evaluate(expression):
                return
            time.sleep(.1)
        raise AssertionError('Browser condition timed out: ' + expression)
