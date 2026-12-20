"""One small Render process can serve other pages while AI or database I/O waits."""
import os
from threading import Event, Thread

workers = int(os.getenv('APP_WEB_WORKERS', '1'))
worker_class = 'gthread'
threads = int(os.getenv('APP_WEB_THREADS', '4'))
timeout = 150
graceful_timeout = 30


def post_worker_init(worker):
    """Run the email queue on a single-process web instance after Gunicorn forks."""
    if os.getenv('NOTIFICATION_EMAIL_INLINE', '').strip().lower() != 'true':
        return
    if worker.cfg.workers != 1:
        worker.log.error('Inline email requires one Gunicorn worker. Use a dedicated notification-worker.')
        return

    from app.services.notification_service import run_worker_cycle

    stop = Event()

    def poll():
        previous = None
        while worker.alive and not stop.is_set():
            try:
                # Release the session and its connection before sleeping.
                with worker.wsgi.app_context():
                    state = run_worker_cycle(batch_size=5, email_only=True)['email']
            except Exception as exc:
                state = 'error'
                worker.log.error('Inline email cycle failed (%s)', type(exc).__name__)
            if state != previous:
                worker.log.info('Inline email queue state=%s interval=15s', state)
                previous = state
            stop.wait(15)

    thread = Thread(target=poll, name='notification-email', daemon=True)
    worker.email_poller = stop, thread
    thread.start()


def worker_exit(server, worker):
    poller = getattr(worker, 'email_poller', None)
    if poller:
        stop, thread = poller
        stop.set()
        thread.join(timeout=22)
