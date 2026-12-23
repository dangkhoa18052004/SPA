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
  An explicitly uncertain valid top-1 is retained as guess_type / guess_probability for a tentative broad group,
  without promoting it to a confirmed type or including it in highlights/recommendations.
- engine 'c3' (AI_SKIN_ENGINE=c3: BinSpa_AI C3 S1T1 research server, POST /api/analyze): 8 classes (5 acne types +
  melasma, atrophic_scar, hypertrophic_scar). Every returned box already passed the model's per-class threshold, so
  it is shown with its type (tier A, reliable). Its score is NOT a probability of being right: it is kept only to
  order the list, never shown. The research statement is stored and shown. The big preview image is dropped.
Nothing but reliable lesions is used for the highlights or for service recommendations. Each lesion keeps the id
of its place in the AI's predictions; an invalid type, group or probability is shown as location only, never
promoted.

Skinive second opinion (SKINIVE_URL set): for one lesion of a stored analysis, the server sends the stored photo and
the stored box (never a box from the browser) to the BinSpa_AI Skinive service, which crops a square region around
it. Needs the customer's consent each time (SKINIVE_CONSENT_VERSION): the region is sent to and stored by Skinive,
an outside company. The filtered answer is saved in the analysis result, so asking again costs nothing.
"""
from ..time_utils import vn_iso
from ..time_utils import vn_now
import io
import math
import os
import uuid
from threading import Lock
from datetime import datetime

import requests
from flask import current_app

from ..extensions import db
from ..skin_models import SkinAnalysis

CONSENT_VERSION = '2026-10-21'
FORMATS = {'JPEG', 'PNG', 'WEBP', 'MPO'}
MAX_PIXELS = 40_000_000
MAX_SIDE = 4096
_image_preparation_lock = Lock()
TYPE_LABELS = {
    'closed_comedo': 'Mụn đầu trắng',
    'open_comedo': 'Mụn đầu đen',
    'papule': 'Sẩn viêm',
    'pustule': 'Mụn mủ',
    'nodule': 'Nốt (mụn bọc)',
    'melasma': 'Nám',
    'atrophic_scar': 'Sẹo lõm',
    'hypertrophic_scar': 'Sẹo lồi',
}
GROUP_LABELS = {'inflammatory': 'Mụn viêm', 'non_inflammatory': 'Mụn không viêm',
                'pigmentation': 'Nám / tăng sắc tố', 'scar': 'Sẹo'}
TYPE_GROUPS = {'closed_comedo': 'non_inflammatory', 'open_comedo': 'non_inflammatory', 'papule': 'inflammatory',
               'pustule': 'inflammatory', 'nodule': 'inflammatory', 'melasma': 'pigmentation',
               'atrophic_scar': 'scar', 'hypertrophic_scar': 'scar'}
C3_SEEDS = (2026, 43, 44)
SKINIVE_CONSENT_VERSION = '2026-11-27'
SKINIVE_OUTCOMES = ('predict_success', 'validate_rejected_no_predict')  # answered by Skinive: saved, never re-asked
SKINIVE_ERRORS = {
    'scan_budget_exhausted': ('Bin Spa đã dùng hết lượt hỏi Skinive của bản thử nghiệm.', 503),
    'previous_attempt_unreconciled': ('Lần hỏi Skinive trước chưa rõ kết quả. Bin Spa cần kiểm tra trước khi hỏi tiếp.', 503),
    'SKINIVE_DERM_API_TOKEN_empty': ('Chức năng hỏi ý kiến Skinive chưa được cấu hình.', 503),
    'bbox_outside_image': ('Vị trí nốt này nằm ngoài ảnh nên không gửi được cho Skinive.', 400),
}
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
    # Decode one upload at a time and shrink before allocating RGB/EXIF copies.
    # The lock covers preparation only, never the remote model request.
    with _image_preparation_lock:
        try:
            with Image.open(io.BytesIO(data)) as original:
                if original.format not in FORMATS:
                    raise SkinAnalysisError('Chỉ nhận ảnh JPG, PNG hoặc WebP.')
                if original.width * original.height > MAX_PIXELS:
                    raise SkinAnalysisError('Ảnh quá lớn. Vui lòng chọn ảnh không quá 40 triệu điểm ảnh.')
                original.draft('RGB', (MAX_SIDE, MAX_SIDE))
                original.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
                with ImageOps.exif_transpose(original) as oriented, oriented.convert('RGB') as image, io.BytesIO() as out:
                    image.save(out, 'JPEG', quality=92)
                    return out.getvalue(), image.width, image.height
        except SkinAnalysisError:
            raise
        except Exception:
            raise SkinAnalysisError('Không đọc được ảnh. Vui lòng chọn ảnh khác.')


def call_ai(jpeg):
    """POST the photo to the AI service -> its JSON result (C3 results normalised by normalize_c3)."""
    url = current_app.config.get('AI_SKIN_URL', '').rstrip('/')
    if not url:
        raise SkinAnalysisError('Chức năng phân tích da chưa được cấu hình.', 503)
    c3 = current_app.config.get('AI_SKIN_ENGINE') == 'c3'
    headers = {}
    if current_app.config.get('AI_SKIN_KEY'):
        headers['X-API-Key'] = current_app.config['AI_SKIN_KEY']
    data = None
    if c3:
        seed = current_app.config.get('AI_SKIN_C3_SEED', 2026)
        data = {'seed': str(seed if seed in C3_SEEDS else 2026)}
    try:
        r = requests.post(f'{url}/api/analyze' if c3 else f'{url}/analyze', files={'image': ('photo.jpg', jpeg, 'image/jpeg')},
                          data=data, headers=headers, timeout=current_app.config.get('AI_SKIN_TIMEOUT', 60))
    except requests.RequestException:
        current_app.logger.warning('skin analysis: AI service unreachable at %s', url)
        raise SkinAnalysisError('Dịch vụ phân tích da đang tạm ngừng. Vui lòng thử lại sau.', 503)
    if r.status_code != 200:
        current_app.logger.warning('skin analysis: AI service returned %s', r.status_code)
        if c3 and r.status_code == 503:
            raise SkinAnalysisError('Dịch vụ phân tích da đang bận. Vui lòng thử lại sau ít phút.', 503)
        raise SkinAnalysisError('Dịch vụ phân tích da gặp lỗi. Vui lòng thử lại sau.', 502)
    try:
        result = r.json()
    except ValueError:
        raise SkinAnalysisError('Dịch vụ phân tích da trả về kết quả không hợp lệ.', 502)
    return normalize_c3(result) if c3 else result


def normalize_c3(raw):
    """C3 S1T1 /api/analyze JSON -> the stored result: engine 'c3', analysis_status 'ok', no preview image."""
    if not isinstance(raw, dict) or raw.get('status') not in ('processed', 'no_predictions_above_threshold'):
        raise SkinAnalysisError('Dịch vụ phân tích da trả về kết quả không hợp lệ.', 502)
    predictions = []
    for p in raw.get('predictions') if isinstance(raw.get('predictions'), list) else []:
        p = p if isinstance(p, dict) else {}
        predictions.append(dict(bbox=p.get('bbox_xyxy'), type=p.get('label'), score=p.get('score'),
                                source=p.get('source') if isinstance(p.get('source'), str) else None))
    warnings = [dict(code='c3_note', message=w) for w in raw.get('warnings') or [] if isinstance(w, str) and w]
    keep = {k: raw.get(k) for k in ('seed', 'model', 'model_sha256', 'bundle_sha256', 'threshold_profile') if k in raw}
    return dict(engine='c3', analysis_status='ok', image_size=raw.get('image_size'), predictions=predictions,
                statement=raw.get('statement') if isinstance(raw.get('statement'), str) else None,
                warnings=warnings, research_only=True, **keep)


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


def c3_lesions(result):
    """C3 predictions -> lesions: a known type with a valid score is tier A (it passed the per-class threshold);
    anything invalid is location only. probability carries the model score for ordering only (not shown)."""
    out = []
    predictions = result.get('predictions')
    for i, p in enumerate(predictions if isinstance(predictions, list) else [], 1):
        p = p if isinstance(p, dict) else {}
        score = _probability(p.get('score'))
        typed = p.get('type') in TYPE_LABELS and score is not None
        out.append(dict(id=i, bbox=_bbox(p.get('bbox')), tier='A' if typed else 'C',
                        type=p['type'] if typed else None, group=TYPE_GROUPS[p['type']] if typed else None,
                        label=TYPE_LABELS[p['type']] if typed else LOCATION_LABEL,
                        probability=score if typed else None, low_confidence=False, reliable=typed,
                        alternatives=[], guess_type=None, guess_probability=None))
    return out


def lesions(result):
    """AI predictions -> what the page needs: id, box, and the type when the AI is confident (every type in demo).
    A missing type_status counts as not confident; an invalid top-1 is never replaced by the next option."""
    if result.get('engine') == 'tiered':
        return tiered_lesions(result)
    if result.get('engine') == 'c3':
        return c3_lesions(result)
    status, out = result.get('analysis_status'), []
    predictions = result.get('predictions')
    for i, p in enumerate(predictions if isinstance(predictions, list) else [], 1):
        p = p if isinstance(p, dict) else {}
        top3 = p.get('top3') if isinstance(p.get('top3'), list) else []
        top = _option(top3[0]) if top3 else None
        confident = p.get('type_status') == 'confident'
        shown = top is not None and (status == 'demo' or (confident and status == 'ok'))
        # Preserve an explicitly uncertain top-1 for the UI's tentative broad group.
        # It remains excluded from confirmed types, highlights and recommendations.
        guess = top if not shown and status == 'ok' and p.get('type_status') == 'uncertain' else None
        out.append(dict(id=i, bbox=_bbox(p.get('bbox')), type=top['type'] if shown else None,
                        label=top['label'] if shown else 'Chưa xác định loại',
                        probability=top['probability'] if shown else None,
                        low_confidence=shown and not confident,
                        reliable=shown and confident and status == 'ok',
                        alternatives=[o for o in map(_option, top3[1:]) if o] if shown else [],
                        guess_type=guess['type'] if guess else None,
                        guess_probability=guess['probability'] if guess else None))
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
    engine = result.get('engine') if result.get('engine') in ('tiered', 'c3') else 'legacy'
    tiered = engine != 'legacy'  # tiered and c3 share warnings[] and statement
    check = result.get('input_check') if isinstance(result.get('input_check'), dict) else {}
    retake = result.get('analysis_status') == 'retake_photo'
    statement = result.get('statement') if tiered and isinstance(result.get('statement'), str) else None
    if statement:
        statement = statement.replace('AI đoán (chưa chắc)', 'AI đoán')
    return dict(status=result.get('analysis_status'), engine=engine, message=result.get('message'),
                reasons=_messages(result.get('warnings') if tiered and isinstance(result.get('warnings'), list) else check.get('reasons')),
                image_size=result.get('image_size'), lesion_count=None if retake else len(items), lesions=items,
                reliable_count=sum(1 for x in items if x['reliable']),
                highlights=type_groups(items)[:HIGHLIGHT_TYPES],
                type_counts=counts(items), group_counts=group_counts(items),
                location_only_count=sum(1 for x in items if x.get('tier') == 'C'),
                guess_counts=guess_counts(items),
                type_labels=TYPE_LABELS, group_labels=GROUP_LABELS, statement=statement,
                disclaimer=result.get('disclaimer'),
                skinive=result.get('skinive') if isinstance(result.get('skinive'), dict) else {})


def serialize(row, include_batch=True):
    res_dict = row.result if isinstance(row.result, dict) else {}
    data = dict(id=row.id, created_at=vn_iso(row.created_at), has_image=bool(row.image_file),
                image_url=f'/api/me/skin-analyses/{row.id}/image' if row.image_file else None,
                angle=res_dict.get('angle', 'Chính diện'),
                batch_id=res_dict.get('batch_id'),
                skinive_enabled=skinive_enabled(),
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
    from . import upload_storage
    upload_key = f'skin/{int(makh)}/{name}'
    upload_storage.write(upload_key, jpeg, 'image/jpeg')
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
        if not upload_storage.database_enabled():
            upload_storage.delete(upload_key)
        raise
    return dict(saved=True, **serialize(row))


def owned(makh, analysis_id):
    row = SkinAnalysis.query.filter_by(id=analysis_id, makh=makh).first()
    if row is None:
        raise SkinAnalysisError('Không tìm thấy kết quả phân tích.', 404)
    return row


def type_summary(type_counts):
    """Shown types with their Vietnamese label, most frequent first; unknown codes are dropped."""
    counts = type_counts if isinstance(type_counts, dict) else {}
    rows = [dict(code=code, label=TYPE_LABELS[code], group=GROUP_LABELS[TYPE_GROUPS[code]], count=count)
            for code, count in counts.items() if code in TYPE_LABELS and isinstance(count, int) and count > 0]
    return sorted(rows, key=lambda row: (-row['count'], list(TYPE_LABELS).index(row['code'])))


def history(makh, limit=30):
    rows = SkinAnalysis.query.filter_by(makh=makh).order_by(SkinAnalysis.created_at.desc()).limit(limit).all()
    return [dict(id=r.id, created_at=vn_iso(r.created_at), status=r.status, lesion_count=r.lesion_count,
                 confident_count=r.confident_count, type_counts=r.type_counts, types=type_summary(r.type_counts),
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


def image_bytes(makh, analysis_id):
    from . import upload_storage
    row = owned(makh, analysis_id)
    stored = upload_storage.read(f'skin/{int(makh)}/{row.image_file}') if row.image_file else None
    if not stored:
        raise SkinAnalysisError('Ảnh đã bị xóa.', 404)
    return stored[0]


def delete(makh, analysis_id):
    row = owned(makh, analysis_id)
    if row.image_file:
        from . import upload_storage
        upload_storage.delete(f'skin/{int(makh)}/{row.image_file}')
    db.session.delete(row)
    db.session.commit()
    from . import skin_recommendation_service
    skin_recommendation_service.forget(makh, analysis_id)


# --- Skinive second opinion for one lesion ----------------------------------------------------------------------

def skinive_enabled():
    return bool(current_app.config.get('SKINIVE_URL'))


def _text(value, limit):
    return ' '.join(value.split())[:limit] if isinstance(value, str) and value.strip() else None


def _skinive_record(body):
    """Keep only what the page shows: outcome, region, top-3 names/percentages, short recommendation."""
    predict = body.get('predict') if isinstance(body.get('predict'), dict) else {}
    top = []
    for t in predict.get('top') if isinstance(predict.get('top'), list) else []:
        if isinstance(t, dict) and _text(t.get('class'), 80):
            pct = _number(t.get('probability'))
            top.append(dict(name=_text(t.get('class'), 80), code=_text(t.get('class_raw'), 60),
                            percent=round(pct, 1) if pct is not None and 0 <= pct <= 100 else None,
                            risk=_text(t.get('risk_level'), 20)))
    region = body.get('region')
    region = [int(v) for v in region] if isinstance(region, list) and len(region) == 4 and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) for v in region) else None
    return dict(outcome=body.get('outcome'), asked_at=vn_iso(vn_now()), consent_version=SKINIVE_CONSENT_VERSION,
                region=region, top=top[:3], recommendation=_text(predict.get('recommendation'), 300))


def skinive_opinion(makh, analysis_id, lesion_id, consent):
    """Ask Skinive about one stored lesion (or return the saved answer). Raises SkinAnalysisError with a page message."""
    if not skinive_enabled():
        raise SkinAnalysisError('Chức năng hỏi ý kiến Skinive chưa được bật.', 404)
    row = owned(makh, analysis_id)
    result = row.result if isinstance(row.result, dict) else {}
    saved = (result.get('skinive') if isinstance(result.get('skinive'), dict) else {}).get(str(lesion_id))
    if isinstance(saved, dict):
        return dict(saved, lesion_id=lesion_id, cached=True)
    if not consent:
        raise SkinAnalysisError('Vui lòng đồng ý gửi vùng ảnh quanh nốt này cho Skinive trước khi tiếp tục.')
    lesion = next((x for x in lesions(result) if x['id'] == lesion_id), None)
    if lesion is None:
        raise SkinAnalysisError('Không tìm thấy nốt này trong kết quả phân tích.', 404)
    if not lesion['bbox']:
        raise SkinAnalysisError('Nốt này chưa có vị trí trên ảnh nên không gửi được cho Skinive.')
    jpeg = image_bytes(makh, analysis_id)
    url = current_app.config['SKINIVE_URL'].rstrip('/')
    headers = {'X-API-Key': current_app.config['SKINIVE_KEY']} if current_app.config.get('SKINIVE_KEY') else {}
    try:
        r = requests.post(f'{url}/skinive', files={'image': ('photo.jpg', jpeg, 'image/jpeg')},
                          data={'bbox': ','.join(f'{v:g}' for v in lesion['bbox'])}, headers=headers,
                          timeout=current_app.config.get('SKINIVE_TIMEOUT', 120))
    except requests.RequestException:
        current_app.logger.warning('skinive: service unreachable at %s', url)
        raise SkinAnalysisError('Dịch vụ Skinive đang tạm ngừng. Vui lòng thử lại sau.', 503)
    try:
        body = r.json()
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    outcome = body.get('outcome') if isinstance(body.get('outcome'), str) else ''
    code = body.get('error') if isinstance(body.get('error'), str) else outcome.removeprefix('stopped_')
    if r.status_code != 200 or outcome not in SKINIVE_OUTCOMES:
        current_app.logger.warning('skinive: HTTP %s outcome %s', r.status_code, outcome or code)
        message, status = SKINIVE_ERRORS.get(code, ('Skinive chưa trả được kết quả cho nốt này. Vui lòng thử lại sau.', 502))
        raise SkinAnalysisError(message, status)
    record = _skinive_record(body)
    stored = dict(result.get('skinive') if isinstance(result.get('skinive'), dict) else {})
    stored[str(lesion_id)] = record
    row.result = dict(result, skinive=stored)  # a new dict, so the JSON column change is detected
    db.session.commit()
    return dict(record, lesion_id=lesion_id, cached=False)
