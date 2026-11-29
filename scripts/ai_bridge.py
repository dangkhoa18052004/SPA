"""Authenticated loopback gateway for a named Cloudflare Tunnel to the local AI.

The public tunnel targets 127.0.0.1:8016, never the unauthenticated model port.
Only inference and health paths are forwarded. Photos stay in memory.
"""
import argparse
import hmac
from pathlib import Path
from threading import BoundedSemaphore

from dotenv import dotenv_values
from flask import Flask, Response, jsonify, request
import requests

ROOT = Path(__file__).resolve().parents[1]


def create_bridge(key, *, skinive_key='', sender=requests.request):
    if len(key) < 32:
        raise ValueError('AI bridge requires a key of at least 32 characters')
    app = Flask(__name__, static_folder=None)
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
    slots = BoundedSemaphore(1)
    app.extensions['inference_slot'] = slots
    targets = {
        ('GET', '/health'): ('http://127.0.0.1:8012/health', False),
        ('POST', '/api/analyze'): ('http://127.0.0.1:8012/api/analyze', True),
        ('GET', '/skinive/status'): ('http://127.0.0.1:8015/skinive/status', False),
        ('POST', '/skinive'): ('http://127.0.0.1:8015/skinive', True),
    }

    @app.before_request
    def authenticate():
        if not hmac.compare_digest(request.headers.get('X-API-Key', '').encode(), key.encode()):
            return jsonify(status='unauthorized'), 401

    @app.after_request
    def protect(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @app.route('/health', methods=['GET'])
    @app.route('/api/analyze', methods=['POST'])
    @app.route('/skinive/status', methods=['GET'])
    @app.route('/skinive', methods=['POST'])
    def forward():
        target = targets.get((request.method, request.path))
        if not target:
            return jsonify(status='not_found'), 404
        url, inference = target
        if inference and not slots.acquire(blocking=False):
            return jsonify(status='busy'), 503
        try:
            headers = {}
            if request.content_type:
                headers['Content-Type'] = request.content_type
            if request.path.startswith('/skinive') and skinive_key:
                headers['X-API-Key'] = skinive_key
            result = sender(request.method, url, data=request.get_data(cache=False) if inference else None,
                headers=headers, timeout=(5, 120), allow_redirects=False)
            if result.is_redirect or 'application/json' not in result.headers.get('Content-Type', ''):
                return jsonify(status='upstream_error'), 502
            return Response(result.content, status=result.status_code, mimetype='application/json')
        except requests.RequestException:
            return jsonify(status='unavailable'), 503
        finally:
            if inference:
                slots.release()

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8016)
    args = parser.parse_args()
    values = dotenv_values(ROOT / '.env.ai-bridge.local')
    app = create_bridge(values.get('AI_BRIDGE_KEY', ''), skinive_key=values.get('SKINIVE_SERVICE_KEY', ''))
    from werkzeug.serving import make_server
    server = make_server('127.0.0.1', args.port, app, threaded=True)
    print(f'Authenticated AI bridge listening on loopback port {args.port}', flush=True)
    server.serve_forever()


if __name__ == '__main__':
    main()
