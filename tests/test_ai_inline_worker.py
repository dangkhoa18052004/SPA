import threading
import time

from app.extensions import db
from app.models import AIChatJob
from app.services import ai_chat_jobs as jobs, ai_service
from test_ai_chat_jobs import payload


def wait_for(predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.01)
    raise AssertionError('AI inline worker did not finish')


def test_inline_worker_finishes_a_job_after_the_submit_connection_returns(app, client, customer_auth_headers, monkeypatch):
    app.config.update(AI_CHAT_JOBS_ENABLED=True, AI_CHAT_INLINE_WORKER_ENABLED=True, GEMINI_API_KEY='inline-fixture')
    started, release = threading.Event(), threading.Event()
    calls = []
    def provider(message, **kwargs):
        calls.append(message); started.set()
        assert release.wait(5)
        return dict(reply='Available spa services', draft=None)
    monkeypatch.setattr(ai_service, 'chat', provider)
    body = payload()
    response = client.post('/api/ai/chat/jobs', headers=customer_auth_headers, json=body)
    assert response.status_code == 202 and started.wait(5)
    # Repeated wakeups while a provider is busy must not duplicate its invocation.
    for _ in range(20):
        jobs.wake_worker(app)
    release.set()
    state = app.extensions['ai_inline_worker']
    wait_for(lambda: state['thread'] is None)
    result = app.test_client().get('/api/ai/chat/jobs/' + body['request_id'], headers=customer_auth_headers)
    assert result.json['status'] == 'SUCCEEDED'
    assert result.json['result']['reply'] == 'Available spa services'
    assert len(calls) == 1
    with app.app_context():
        assert AIChatJob.query.count() == 1


def test_inline_worker_is_opt_in_and_does_not_start_for_external_worker_mode(app):
    app.config.update(AI_CHAT_JOBS_ENABLED=True, AI_CHAT_INLINE_WORKER_ENABLED=False)
    jobs.wake_worker(app)
    assert 'ai_inline_worker' not in app.extensions
