"""One small Render process can serve other pages while AI or database I/O waits."""
import os

workers = int(os.getenv('APP_WEB_WORKERS', '1'))
worker_class = 'gthread'
threads = int(os.getenv('APP_WEB_THREADS', '4'))
timeout = 150
graceful_timeout = 30
