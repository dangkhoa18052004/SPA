"""Customer skin (acne) analysis through the local BinSpa AI service (BinSpa_AI repo, api/server.py).

The website only forwards the photo and keeps the result; all AI logic lives in the AI service.
- Nothing is analysed or stored without the customer's explicit consent (CONSENT_VERSION).
- The photo is decoded, EXIF-rotated and re-encoded as JPEG here; the same bytes are sent to the AI and
  stored, so the returned boxes match the stored photo.
- "retake_photo" results (photo unfit for analysis) are returned but never stored.
- "demo" results (AI service started with --demo): every lesion gets its top-1 type, flagged low_confidence when
  the AI's calibrated probability is below its threshold; the page says the types are only indicative.
- Photos are private: uploads/skin/<makh>/, served only to their owner; deleting an analysis deletes the photo.

AI contracts (both kept: saved results of either engine stay readable):
- engine 'tiered' (BinSpa_AI default, scripts/phase2/tiered_pipeline.py): analysis_status always 'ok'; each
  prediction has a tier: 'A' = type (+ group, probability = chance the type shown is right), 'B' = group
  inflammatory / non_inflammatory (+ probability), 'C' = location only. warnings[] {code, message} never block;
  statement = the measured-accuracy sentence the page must show. Only tier A lesions are "reliable". Tier B / C
  lesions may carry guess_type + guess_probability: the AI's uncertain top-1 type, shown as "AI đoán: ..."
  with low_confidence, never counted as a type, highlighted or used for service suggestions.
- legacy (BinSpa_AI --engine legacy, AcnePipeline.analyze): predictions[] = bbox (pixels), detection_confidence,
  top3 [{type, probability}] and type_status 'confident' | 'uncertain'. A lesion is "reliable" only in an 'ok'
  result, with type_status 'confident' and a known type with a probability in [0, 1].
Nothing but reliable lesions is used for the highlights or for service recommendations. Each lesion keeps the id
of its place in the AI's predictions; an invalid type, group or probability is shown as location only, never
promoted.
"""
from ..time_utils import vn_iso
from ..time_utils import vn_now
import io
import math
import os
import uuid
from datetime import datetime

import requests
from flask import current_app

from ..extensions import db
from ..skin_models import SkinAnalysis

CONSENT_VERSION = '2026-10-21'
FORMATS = {'JPEG', 'PNG', 'WEBP', 'MPO'}
MAX_PIXELS = 40_000_000
MAX_SIDE = 4096
TYPE_LABELS = {
    'closed_comedo': 'Mụn đầu trắng',
    'open_comedo': 'Mụn đầu đen',
    'papule': 'Sẩn viêm',
    'pustule': 'Mụn mủ',
    'nodule': 'Nốt (mụn bọc)',
}
GROUP_LABELS = {'inflammatory': 'Mụn viêm', 'non_inflammatory': 'Mụn không viêm'}
LOCATION_LABEL = 'Nghi là mụn (chưa rõ loại)'
HIGHLIGHT_TYPES = 3  # design default, not a medical threshold


class SkinAnalysisError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message, self.status_code = message, status_code


def prepare_image(data):
    """bytes -> (JPEG bytes, width, height), EXIF orientation applied."""
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in FORMATS:
            raise SkinAnalysisError('Chỉ nhận ảnh JPG, PNG hoặc WebP.')
        img = ImageOps.exif_transpose(img).convert('RGB')
    except SkinAnalysisError:
        raise
    except Exception:
        raise SkinAnalysisError('Không đọc được ảnh. Vui lòng chọn ảnh khác.')
    if max(img.size) > MAX_SIDE:
        img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, 'JPEG', quality=92)
    return out.getvalue(), img.width, img.height


def call_ai(jpeg):
    """POST the photo to the AI service -> its JSON result."""
    url = current_app.config.get('AI_SKIN_URL', '').rstrip('/')
    if not url:
        raise SkinAnalysisError('Chức năng phân tích da chưa được cấu hình.', 503)
    headers = {}
    if current_app.config.get('AI_SKIN_KEY'):
        headers['X-API-Key'] = current_app.config['AI_SKIN_KEY']
    try:
        r = requests.post(f'{url}/analyze', files={'image': ('photo.jpg', jpeg, 'image/jpeg')}, headers=headers,
                          timeout=current_app.config.get('AI_SKIN_TIMEOUT', 60))
    except requests.RequestException:
        current_app.logger.warning('skin analysis: AI service unreachable at %s', url)
        raise SkinAnalysisError('Dịch vụ phân tích da đang tạm ngừng. Vui lòng thử lại sau.', 503)
    if r.status_code != 200:
        current_app.logger.warning('skin analysis: AI service returned %s', r.status_code)
        raise SkinAnalysisError('Dịch vụ phân tích da gặp lỗi. Vui lòng thử lại sau.', 502)
    return r.json()


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _probability(value):
    value = _number(value)
    return value if value is not None and 0 <= value <= 1 else None


def _bbox(value):
    """[x1, y1, x2, y2] with x2 > x1 and y2 > y1, else None (the lesion is listed but not drawn)."""
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    box = [_number(v) for v in value]
    if None in box or box[2] <= box[0] or box[3] <= box[1]:
        return None
    return box


def _option(item):
    """A top3 entry with a known type and a valid probability, else None."""
    if not isinstance(item, dict) or item.get('type') not in TYPE_LABELS:
        return None
    probability = _probability(item.get('probability'))
    return None if probability is None else dict(type=item['type'], label=TYPE_LABELS[item['type']],
                                                  probability=probability)


def tiered_lesions(result):
    """Tiered AI predictions -> lesions: tier A type (reliable), tier B group, otherwise location only."""
    out = []
    predictions = result.get('predictions')
    for i, p in enumerate(predictions if isinstance(predictions, list) else [], 1):
        p = p if isinstance(p, dict) else {}
        tier, probability = p.get('tier'), _probability(p.get('probability'))
        typed = tier == 'A' and p.get('type') in TYPE_LABELS and probability is not None
        grouped = tier in ('A', 'B') and p.get('group') in GROUP_LABELS and probability is not None
        guess_probability = _probability(p.get('guess_probability'))
        guess = None if typed or p.get('guess_type') not in TYPE_LABELS or guess_probability is None else p['guess_type']
        if typed:
            label = TYPE_LABELS[p['type']]
        elif grouped:
            label = GROUP_LABELS[p['group']]
        else:
            label = LOCATION_LABEL
        if guess:  # the AI's uncertain top-1 type: shown as a guess, never a reliable type
            label = (f'{label} · ' if grouped else '') + f'AI đoán: {TYPE_LABELS[guess]}'
        out.append(dict(id=i, bbox=_bbox(p.get('bbox')), tier='A' if typed else 'B' if grouped else 'C',
                        type=p['type'] if typed else None, group=p['group'] if grouped else None, label=label,
                        probability=probability if typed or grouped else guess_probability if guess else None,
                        low_confidence=bool(guess), reliable=typed, alternatives=[],
                        guess_type=guess, guess_probability=guess_probability if guess else None))
    return out


def lesions(result):
    """AI predictions -> what the page needs: id, box, and the type when the AI is confident (every type in demo).
    A missing type_status counts as not confident; an invalid top-1 is never replaced by the next option."""
    if result.get('engine') == 'tiered':
        return tiered_lesions(result)
    status, out = result.get('analysis_status'), []
    predictions = result.get('predictions')
    for i, p in enumerate(predictions if isinstance(predictions, list) else [], 1):
        p = p if isinstance(p, dict) else {}
        top3 = p.get('top3') if isinstance(p.get('top3'), list) else []
        top = _option(top3[0]) if top3 else None
        confident = p.get('type_status') == 'confident'
        shown = top is not None and (status == 'demo' or (confident and status == 'ok'))
        out.append(dict(id=i, bbox=_bbox(p.get('bbox')), type=top['type'] if shown else None,
                        label=top['label'] if shown else 'Chưa xác định loại',
                        probability=top['probability'] if shown else None,
                        low_confidence=shown and not confident,
                        reliable=shown and confident and status == 'ok',
                        alternatives=[o for o in map(_option, top3[1:]) if o] if shown else []))
    return out


def counts(items):
    c = {}
    for x in items:
        if x['type']:
            c[x['type']] = c.get(x['type'], 0) + 1
    return c


def type_groups(items, demo=False):
    """Reliable lesions per type, strongest first: highest AI confidence in the group, then count, then type code.
    demo=True: every typed lesion of a demo result counts (service suggestions only, never the highlights).
    max_probability is the best single lesion of the group, not a confidence for the whole type."""
    groups = {}
    for x in items:
        if x['reliable'] or (demo and x['type']):
            group = groups.setdefault(x['type'], dict(type=x['type'], label=x['label'], count=0, max_probability=0.0))
            group['count'] += 1
            group['max_probability'] = max(group['max_probability'], x['probability'])
    return sorted(groups.values(), key=lambda g: (-g['max_probability'], -g['count'], g['type']))


def group_counts(items):
    c = {}
    for x in items:
        if x.get('group') and not x['type']:
            c[x['group']] = c.get(x['group'], 0) + 1
    return c


def guess_counts(items):
    c = {}
    for x in items:
        if x.get('guess_type'):
            c[x['guess_type']] = c.get(x['guess_type'], 0) + 1
    return c


def _messages(entries):
    return [r['message'] for r in entries or [] if isinstance(r, dict) and isinstance(r.get('message'), str) and r['message']]


def public_result(result):
    items = lesions(result)
    tiered = result.get('engine') == 'tiered'
    check = result.get('input_check') if isinstance(result.get('input_check'), dict) else {}
    retake = result.get('analysis_status') == 'retake_photo'
    statement = result.get('statement') if tiered and isinstance(result.get('statement'), str) else None
    if statement:
        statement = statement.replace('AI đoán (chưa chắc)', 'AI đoán')
    return dict(status=result.get('analysis_status'), engine='tiered' if tiered else 'legacy', message=result.get('message'),
                reasons=_messages(result.get('warnings') if tiered and isinstance(result.get('warnings'), list) else check.get('reasons')),
                image_size=result.get('image_size'), lesion_count=None if retake else len(items), lesions=items,
                reliable_count=sum(1 for x in items if x['reliable']),
                highlights=type_groups(items)[:HIGHLIGHT_TYPES],
                type_counts=counts(items), group_counts=group_counts(items),
                location_only_count=sum(1 for x in items if x.get('tier') == 'C'),
                guess_counts=guess_counts(items),
                type_labels=TYPE_LABELS, group_labels=GROUP_LABELS, statement=statement,
                disclaimer=result.get('disclaimer'))


def serialize(row, include_batch=True):
    res_dict = row.result if isinstance(row.result, dict) else {}
    data = dict(id=row.id, created_at=vn_iso(row.created_at), has_image=bool(row.image_file),
                image_url=f'/api/me/skin-analyses/{row.id}/image' if row.image_file else None,
                angle=res_dict.get('angle', 'Chính diện'),
                batch_id=res_dict.get('batch_id'),
                **public_result(row.result))

    if include_batch:
        batch_id = res_dict.get('batch_id')
        related = []
        if batch_id:
            candidates = SkinAnalysis.query.filter_by(makh=row.makh).filter(SkinAnalysis.id != row.id).all()
            related = [r for r in candidates if (r.result or {}).get('batch_id') == batch_id]
        if not related and row.created_at:
            candidates = SkinAnalysis.query.filter_by(makh=row.makh).filter(SkinAnalysis.id != row.id).all()
            related = [r for r in candidates if abs((r.created_at - row.created_at).total_seconds()) <= 120]
        if related:
            data['related_photos'] = [serialize(r, include_batch=False) for r in related]

    return data


def folder(makh):
    path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'skin', str(int(makh)))
    os.makedirs(path, exist_ok=True)
    return path


def analyze(makh, data, consent, angle=None, batch_id=None):
    if not consent:
        raise SkinAnalysisError('Vui lòng đồng ý cho Bin Spa lưu ảnh và kết quả phân tích trước khi tiếp tục.')
    if not data:
        raise SkinAnalysisError('Vui lòng chọn hoặc chụp một ảnh khuôn mặt.')
    jpeg, width, height = prepare_image(data)
    result = call_ai(jpeg)
    status = result.get('analysis_status')
    if status == 'retake_photo':
        return dict(saved=False, **public_result(result))
    if status not in ('ok', 'location_only', 'demo'):
        raise SkinAnalysisError('Dịch vụ phân tích da trả về kết quả không hợp lệ.', 502)
    name = f'{uuid.uuid4().hex}.jpg'
    with open(os.path.join(folder(makh), name), 'wb') as f:
        f.write(jpeg)
    items = lesions(result)
    if angle:
        result['angle'] = angle
    if batch_id:
        result['batch_id'] = batch_id
    row = SkinAnalysis(makh=makh, status=status, lesion_count=len(items),
                       confident_count=sum(1 for x in items if x['type'] and not x['low_confidence']),
                       type_counts=counts(items), result=result,
                       image_file=name, image_width=width, image_height=height, consent_version=CONSENT_VERSION,
                       consent_at=vn_now())
    db.session.add(row)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        os.remove(os.path.join(folder(makh), name))
        raise
    return dict(saved=True, **serialize(row))


def owned(makh, analysis_id):
    row = SkinAnalysis.query.filter_by(id=analysis_id, makh=makh).first()
    if row is None:
        raise SkinAnalysisError('Không tìm thấy kết quả phân tích.', 404)
    return row


def history(makh, limit=30):
    rows = SkinAnalysis.query.filter_by(makh=makh).order_by(SkinAnalysis.created_at.desc()).limit(limit).all()
    return [dict(id=r.id, created_at=vn_iso(r.created_at), status=r.status, lesion_count=r.lesion_count,
                 confident_count=r.confident_count, type_counts=r.type_counts,
                 angle=(r.result or {}).get('angle', 'Chính diện'),
                 batch_id=(r.result or {}).get('batch_id'),
                 has_image=bool(r.image_file),
                 image_url=f'/api/me/skin-analyses/{r.id}/image' if r.image_file else None) for r in rows]


def image_path(makh, analysis_id):
    row = owned(makh, analysis_id)
    path = os.path.join(folder(makh), row.image_file or '')
    if not row.image_file or not os.path.isfile(path):
        raise SkinAnalysisError('Ảnh đã bị xóa.', 404)
    return path


def delete(makh, analysis_id):
    row = owned(makh, analysis_id)
    if row.image_file:
        path = os.path.join(folder(makh), row.image_file)
        if os.path.isfile(path):
            os.remove(path)
    db.session.delete(row)
    db.session.commit()
    from . import skin_recommendation_service
    skin_recommendation_service.forget(makh, analysis_id)
