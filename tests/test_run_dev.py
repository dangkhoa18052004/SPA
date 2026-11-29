import signal

import run_dev


def configure_launcher(monkeypatch):
    monkeypatch.setattr(run_dev, 'load_dotenv', lambda *a: None)
    monkeypatch.setenv('RESEND_API_KEY', 'launcher-test-key')
    handlers = {}
    monkeypatch.setattr(run_dev.signal, 'signal', lambda number, handler: handlers.setdefault(number, handler))
    return handlers


class Child:
    def __init__(self, pid, exit_code=None):
        self.pid = pid
        self.exit_code = exit_code
        self.stopped = False

    def poll(self):
        return self.exit_code

    def send_signal(self, number):
        self.stopped = True
        self.exit_code = 0

    def wait(self, timeout):
        return self.exit_code


def test_launcher_refuses_to_start_web_without_worker_key(monkeypatch):
    configure_launcher(monkeypatch)
    monkeypatch.delenv('RESEND_API_KEY')
    starts = []
    monkeypatch.setattr(run_dev.subprocess, 'Popen', lambda *a, **kw: starts.append(a))
    assert run_dev.run() == 1
    assert not starts


def test_launcher_stops_web_when_worker_exits(monkeypatch):
    configure_launcher(monkeypatch)
    children = [Child(100, 1), Child(200), Child(300)]
    starts = []
    monkeypatch.setattr(run_dev.subprocess, 'Popen', lambda command, **kw: starts.append(command) or children[len(starts)-1])
    if run_dev.os.name != 'nt':
        monkeypatch.setattr(run_dev.os, 'killpg', lambda pid, number: next(child for child in children if child.pid == pid).send_signal(number))
    assert run_dev.run() == 1
    assert children[1].stopped and children[2].stopped
    assert len(starts) == 3


def test_launcher_ctrl_c_stops_all_and_starts_one_worker_of_each_kind(monkeypatch):
    handlers = configure_launcher(monkeypatch)
    children = [Child(100), Child(200), Child(300)]
    starts = []
    monkeypatch.setattr(run_dev.subprocess, 'Popen', lambda command, **kw: starts.append(command) or children[len(starts)-1])
    monkeypatch.setattr(run_dev.time, 'sleep', lambda seconds: handlers[signal.SIGINT](signal.SIGINT, None))
    if run_dev.os.name != 'nt':
        monkeypatch.setattr(run_dev.os, 'killpg', lambda pid, number: next(child for child in children if child.pid == pid).send_signal(number))
    assert run_dev.run(appointment_id=64) == 0
    assert all(child.stopped for child in children)
    assert sum('notification-worker' in command for command in starts) == 1
    assert starts[0][-2:] == ['--appointment-id', '64']
    assert starts[1][-2:] == ['ai', 'chat-worker']
    assert starts[2][-2:] == ['run.py', '--web-only']


def test_default_entrypoint_starts_supervisor(monkeypatch):
    from app.config import Config
    monkeypatch.setattr(Config, 'SQLALCHEMY_DATABASE_URI', 'sqlite://')
    import run as entrypoint
    monkeypatch.delenv('WERKZEUG_RUN_MAIN', raising=False)
    calls = []
    monkeypatch.setattr(run_dev, 'run', lambda: calls.append('supervisor') or 0)
    monkeypatch.setattr(entrypoint.app, 'run', lambda **kw: calls.append('web'))
    assert entrypoint.main([]) == 0
    assert calls == ['supervisor']


def test_web_child_and_reloader_do_not_start_another_worker(monkeypatch):
    from app.config import Config
    monkeypatch.setattr(Config, 'SQLALCHEMY_DATABASE_URI', 'sqlite://')
    import run as entrypoint
    calls = []
    monkeypatch.setattr(run_dev, 'run', lambda: calls.append('supervisor') or 0)
    monkeypatch.setattr(entrypoint.app, 'run', lambda **kw: calls.append('web'))
    monkeypatch.delenv('WERKZEUG_RUN_MAIN', raising=False)
    assert entrypoint.main(['--web-only']) == 0
    monkeypatch.setenv('WERKZEUG_RUN_MAIN', 'true')
    assert entrypoint.main([]) == 0
    assert calls == ['web', 'web']


def test_launcher_https_option_reaches_web_child(monkeypatch):
    handlers = configure_launcher(monkeypatch)
    monkeypatch.delenv('DEV_HTTPS', raising=False)
    children = [Child(100), Child(200), Child(300)]
    starts = []
    def start(command, **options):
        starts.append((command, options))
        return children[len(starts) - 1]
    monkeypatch.setattr(run_dev.subprocess, 'Popen', start)
    monkeypatch.setattr(run_dev.time, 'sleep', lambda seconds: handlers[signal.SIGINT](signal.SIGINT, None))
    if run_dev.os.name != 'nt':
        monkeypatch.setattr(run_dev.os, 'killpg', lambda pid, number: next(child for child in children if child.pid == pid).send_signal(number))
    assert run_dev.main(['--https', '--interval', '20', '--appointment-id', '64']) == 0
    assert starts[0][0][-4:] == ['--interval', '20', '--appointment-id', '64']
    assert starts[2][0][-2:] == ['run.py', '--web-only']
    assert starts[2][1]['env']['DEV_HTTPS'] == '1'
    assert all(child.stopped for child in children)
    assert 'DEV_HTTPS' not in run_dev.os.environ


def test_https_web_entrypoint_uses_tls_handler(monkeypatch):
    from app.config import Config
    from dev_https import TimeoutRequestHandler
    monkeypatch.setattr(Config, 'SQLALCHEMY_DATABASE_URI', 'sqlite://')
    import run as entrypoint
    monkeypatch.delenv('DEV_HTTPS', raising=False)
    monkeypatch.setenv('PORT', '5000')
    context = object()
    calls = []
    monkeypatch.setattr('dev_https.ssl_context', lambda path: context)
    monkeypatch.setattr(entrypoint.app, 'run', lambda **options: calls.append(options))
    assert entrypoint.main(['--web-only', '--https']) == 0
    assert calls[0]['ssl_context'] is context
    assert calls[0]['request_handler'] is TimeoutRequestHandler
    assert calls[0]['threaded'] is True
    assert calls[0]['port'] == 5000
