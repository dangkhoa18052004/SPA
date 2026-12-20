"""A database queue, independent of the browser connection and notification mail worker."""
from ..time_utils import vn_iso
from ..time_utils import vn_now
from datetime import datetime, timedelta
import hashlib
import hmac
import json
import time
import threading
from uuid import UUID
from flask import current_app, g
from sqlalchemy import select, update, or_, and_
from sqlalchemy.exc import IntegrityError
from ..extensions import db
from ..models import AIChatJob, KhachHang, NhanVien
from . import ai_service

TTL = timedelta(hours=2)


def wake_worker(app):
    """Drain queued AI work on demand without an idle database-polling process."""
    if not (app.config.get('AI_CHAT_JOBS_ENABLED') and app.config.get('AI_CHAT_INLINE_WORKER_ENABLED')):
        return
    state = app.extensions.setdefault('ai_inline_worker',
        dict(lock=threading.Lock(), wake=threading.Event(), thread=None))

    def drain():
        try:
            with app.app_context():
                AIChatJob.query.filter(AIChatJob.expires_at < vn_now()).delete(synchronize_session=False)
                db.session.commit()
                while True:
                    state['wake'].clear()
                    while process_next() is not None:
                        pass
                    with state['lock']:
                        if state['wake'].is_set():
                            continue
                        state['thread'] = None
                        return
        except Exception as error:
            app.logger.warning('AI inline worker stopped: %s', type(error).__name__)
            with state['lock']:
                state['thread'] = None

    with state['lock']:
        state['wake'].set()
        if state['thread'] is None:
            thread = threading.Thread(target=drain, name='ai-chat-inline', daemon=True)
            state['thread'] = thread
            thread.start()


def owner_key(actor, anonymous_id):
    kind = actor.get('kind', 'anonymous')
    identity = f'customer:{actor["makh"]}' if kind == 'customer' else f'staff:{actor["manv"]}' if kind == 'staff' else f'anonymous:{anonymous_id}'
    return hmac.new(str(current_app.config['SECRET_KEY']).encode(), identity.encode(), hashlib.sha256).hexdigest()


def valid_id(value):
    try:
        parsed = UUID(value)
        if parsed.version != 4 or str(parsed) != value: raise ValueError()
        return value
    except (ValueError, TypeError, AttributeError):
        raise ai_service.AIError('Mã yêu cầu không hợp lệ.')


def get_job(request_id, owner):
    job = db.session.get(AIChatJob, request_id)
    if not job or not hmac.compare_digest(job.owner_key, owner):
        raise ai_service.AIError('Không tìm thấy yêu cầu này.', 404)
    if job.expires_at <= vn_now():
        raise ai_service.AIError('Yêu cầu đã hết hạn. Vui lòng gửi lại câu hỏi.', 410)
    return job


def serialize(job):
    return dict(success=True, request_id=job.id, status=job.status,
        result=job.result_json if job.status == 'SUCCEEDED' else None,
        message=job.error_message if job.status == 'FAILED' else None,
        error_status=job.error_status, expires_at=vn_iso(job.expires_at))


def submit(data, actor, owner):
    if not isinstance(data, dict): raise ai_service.AIError('Yêu cầu không hợp lệ.')
    request_id = valid_id(data.get('request_id'))
    message = data.get('message')
    if not isinstance(message, str) or not message.strip() or len(message) > ai_service.MAX_MESSAGE_CHARS:
        raise ai_service.AIError('Vui lòng nhập câu hỏi từ 1 đến 1000 ký tự.')
    history = data.get('history', [])
    if not isinstance(history, list): raise ai_service.AIError('Lịch sử hội thoại không hợp lệ.')
    context = []
    for item in history[-ai_service.MAX_HISTORY:]:
        if not isinstance(item, dict) or item.get('role') not in ('user', 'model'):
            continue
        entry = dict(role=item['role'], text=str(item.get('text') or '')[:1000])
        draft_id = item.get('draft_id')
        if item['role'] == 'model' and isinstance(draft_id, str) and len(draft_id) == 36:
            entry['draft_id'] = draft_id
        context.append(entry)
    payload = dict(message=message.strip(), history=context)
    try: digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    except UnicodeError: raise ai_service.AIError('Câu hỏi chứa ký tự không hợp lệ.')
    def existing():
        job = get_job(request_id, owner)
        if not hmac.compare_digest(job.payload_hash, digest):
            raise ai_service.AIError('Mã yêu cầu này đã dùng cho câu hỏi khác.', 409)
        return job
    if db.session.get(AIChatJob, request_id): return existing()
    if not ai_service.is_configured(): raise ai_service.AINotConfigured('Trợ lý AI chưa được cấu hình.')
    if AIChatJob.query.filter(AIChatJob.owner_key == owner, AIChatJob.status.in_(['PENDING', 'PROCESSING']), AIChatJob.expires_at > vn_now()).count() >= 3:
        raise ai_service.AIError('Bạn đang có câu hỏi chờ trả lời. Vui lòng chờ một chút.', 429)
    # Keep only a bounded, scrubbed payload in the short-lived queue. Full history
    # remains in browser storage; never store access tokens or request headers.
    payload = ai_service._scrub_value(payload, [actor.get('name')] if actor.get('name') else [])
    job = AIChatJob(id=request_id, owner_key=owner, actor_kind=actor['kind'],
        actor_id=actor.get('makh') if actor['kind'] == 'customer' else actor.get('manv'),
        payload_hash=digest, payload_json=payload, expires_at=vn_now() + TTL)
    db.session.add(job)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        return existing()
    # Staff choices and simple prepaid bookings use local data. Save draft changes
    # together so a repeated request ID cannot apply a selection twice.
    result = ai_service.draft_followup(message.strip(), context, actor)
    if result:
        job.status, job.result_json, job.completed_at = 'SUCCEEDED', result, vn_now()
        job.started_at = job.completed_at
    db.session.commit()
    return job


def actor_for(job):
    if job.actor_kind == 'customer':
        user = db.session.get(KhachHang, job.actor_id)
        if not user or user.trangthai != 'active': raise ai_service.AIError('Tài khoản không còn hoạt động.', 403)
        return dict(kind='customer', makh=user.makh, name=user.hoten)
    if job.actor_kind == 'staff':
        user = db.session.get(NhanVien, job.actor_id)
        if not user or not user.trangthai: raise ai_service.AIError('Tài khoản không còn hoạt động.', 403)
        return dict(kind='staff', manv=user.manv, name=user.hoten, role=user.role)
    return dict(kind='anonymous')


def expire_stale():
    now = vn_now()
    AIChatJob.query.filter(AIChatJob.status.in_(['PENDING', 'PROCESSING']), or_(AIChatJob.expires_at <= now,
        and_(AIChatJob.status == 'PROCESSING', AIChatJob.started_at < now - timedelta(minutes=5)))).update(
            dict(status='FAILED', error_message='Yêu cầu bị gián đoạn. Vui lòng gửi lại câu hỏi.', error_status=503, completed_at=now), synchronize_session=False)
    db.session.commit()


def process_next():
    if not current_app.config.get('AI_CHAT_JOBS_ENABLED'): return None
    expire_stale()
    candidate = select(AIChatJob.id).where(AIChatJob.status == 'PENDING', AIChatJob.expires_at > vn_now()).order_by(
        AIChatJob.created_at, AIChatJob.id).limit(1).correlate(None)
    if db.engine.dialect.name == 'postgresql': candidate = candidate.with_for_update(skip_locked=True)
    statement = update(AIChatJob).where(AIChatJob.id == candidate.scalar_subquery(), AIChatJob.status == 'PENDING').values(
        status='PROCESSING', started_at=vn_now()).returning(AIChatJob.id)
    request_id = db.session.execute(statement, execution_options={'synchronize_session': False}).scalar_one_or_none()
    db.session.commit()
    if not request_id: return None
    job = db.session.get(AIChatJob, request_id)
    lease = job.started_at
    previous_deadline = g.get('ai_deadline')
    previous_provider_state = {key: g.pop(key, None) for key in ('ai_preferred_model', 'ai_failed_models')}
    try:
        actor = actor_for(job)
        # A queued conversation may need several provider calls. It is independent
        # of the HTTP request deadline and remains well inside the five-minute lease.
        g.ai_deadline = time.monotonic() + 75
        result = ai_service.chat(job.payload_json['message'], history=job.payload_json['history'], actor=actor)
        db.session.execute(update(AIChatJob).where(AIChatJob.id == request_id, AIChatJob.status == 'PROCESSING', AIChatJob.started_at == lease).values(
            status='SUCCEEDED', result_json=result, completed_at=vn_now()), execution_options={'synchronize_session': False})
        db.session.commit()
    except Exception as error:
        db.session.rollback()
        db.session.execute(update(AIChatJob).where(AIChatJob.id == request_id, AIChatJob.status == 'PROCESSING', AIChatJob.started_at == lease).values(status='FAILED',
            error_message=error.message if isinstance(error, ai_service.AIError) else 'Trợ lý chưa xử lý được câu hỏi. Vui lòng thử lại.',
            error_status=error.status_code if isinstance(error, ai_service.AIError) else 500, completed_at=vn_now()), execution_options={'synchronize_session': False})
        db.session.commit()
        current_app.logger.warning('[ai-chat-job] failed id=%s error_type=%s', request_id, type(error).__name__)
    finally:
        if previous_deadline is None: g.pop('ai_deadline', None)
        else: g.ai_deadline = previous_deadline
        for key, value in previous_provider_state.items():
            if value is None: g.pop(key, None)
            else: setattr(g, key, value)
    return request_id
