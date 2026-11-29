import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

spec = importlib.util.spec_from_file_location('ai_bridge', Path(__file__).parents[1] / 'scripts/ai_bridge.py')
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
KEY = 'isolated-bridge-fixture-key-at-least-32-characters'


def response(code=200):
    return SimpleNamespace(content=b'{"status":"ok"}', status_code=code,
        headers={'Content-Type': 'application/json'}, is_redirect=False)


def test_gateway_requires_authentication_and_only_forwards_named_endpoints():
    calls = []
    app = bridge.create_bridge(KEY, sender=lambda *args, **kwargs: calls.append((args, kwargs)) or response())
    client = app.test_client()
    assert client.get('/health').status_code == 401
    assert client.post('/api/analyze', headers={'X-API-Key': 'wrong'}).status_code == 401
    assert not calls
    headers = {'X-API-Key': KEY}
    assert client.get('/api/models', headers=headers).status_code == 404
    assert client.get('/health', headers=headers).status_code == 200
    result = client.post('/api/analyze?url=https://example.com', headers=headers,
        data=b'synthetic-multipart', content_type='multipart/form-data; boundary=fixture')
    assert result.status_code == 200 and result.headers['Cache-Control'] == 'no-store'
    args, options = calls[-1]
    assert args == ('POST', 'http://127.0.0.1:8012/api/analyze')
    assert options['data'] == b'synthetic-multipart' and options['allow_redirects'] is False
    assert 'X-API-Key' not in options['headers']


def test_gateway_bounds_inference_and_releases_the_slot_after_failure():
    def fail(*args, **kwargs):
        raise requests.ConnectionError('local model is unavailable')
    app = bridge.create_bridge(KEY, sender=fail)
    client, headers = app.test_client(), {'X-API-Key': KEY}
    slot = app.extensions['inference_slot']
    slot.acquire()
    assert client.post('/api/analyze', headers=headers).status_code == 503
    slot.release()
    assert client.post('/api/analyze', headers=headers).json['status'] == 'unavailable'
    assert slot.acquire(blocking=False)
    slot.release()


def test_gateway_rejects_large_payloads_redirects_and_weak_configuration():
    with pytest.raises(ValueError):
        bridge.create_bridge('short')
    redirect = response(); redirect.is_redirect = True
    app = bridge.create_bridge(KEY, sender=lambda *args, **kwargs: redirect)
    client, headers = app.test_client(), {'X-API-Key': KEY}
    assert client.get('/health', headers=headers).status_code == 502
    app.config['MAX_CONTENT_LENGTH'] = 10
    assert client.post('/api/analyze', headers=headers, data=b'x' * 11).status_code == 413
    assert app.extensions['inference_slot'].acquire(blocking=False)


def test_skinive_receives_only_its_local_service_key():
    seen = []
    app = bridge.create_bridge(KEY, skinive_key='local-fixture',
        sender=lambda *args, **kwargs: seen.append((args, kwargs)) or response())
    assert app.test_client().get('/skinive/status', headers={'X-API-Key': KEY}).status_code == 200
    args, options = seen[0]
    assert args[1] == 'http://127.0.0.1:8015/skinive/status'
    assert options['headers'] == {'X-API-Key': 'local-fixture'}
