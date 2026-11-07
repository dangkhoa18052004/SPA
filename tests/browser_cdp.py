"""Shared CDP transport for isolated browser checks; not a standalone suite."""
import json
import socket
import time


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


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
