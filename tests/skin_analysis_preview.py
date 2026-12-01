"""Local preview of /skin-analysis on the disposable SQLite test fixture, with a fake AI service and fake Gemini.

python tests/skin_analysis_preview.py [--port 5078]
For a phone on the same LAN, use a locally trusted certificate:
python tests/skin_analysis_preview.py --host 0.0.0.0 --port 5078 --cert <cert.pem> --key <key.pem>
Trust the development CA on the phone and include the PC's LAN IP in the certificate.
Open http://127.0.0.1:5078/__preview/session?customer=1, then switch the fake AI with /__preview/mode?ai=<mode>
(ok | many | few | location_only | demo | empty | retake | tiered | c3 | real) and the fake Gemini with
&gemini=<ok | fail | none>. ok..retake fake the legacy AI contract, tiered fakes the tiered one; real forwards the
photo to the real BinSpa AI service at AI_SKIN_URL (default http://127.0.0.1:8008, start it first).
No Gemini key, customer photo or production database is used.
"""
import argparse
import io
import json
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import conftest
from app.services.auth_session_service import bind_session_version
from flask import jsonify, redirect, request, session
from PIL import Image
from app.extensions import db
from app.models import DanhMucDichVu, DichVu
from app.services import ai_service, skin_analysis_service, skin_recommendation_service

TYPES = ['papule', 'pustule', 'closed_comedo', 'open_comedo', 'nodule']
GROUP = dict(papule='inflammatory', pustule='inflammatory', nodule='inflammatory', closed_comedo='non_inflammatory',
             open_comedo='non_inflammatory')
MODE = {'ai': 'ok', 'gemini': 'ok'}
REAL_AI = skin_analysis_service.call_ai


def fake_tiered(w, h, n=14):
    rng = random.Random(n)
    preds = []
    for i in range(n):
        x, y = rng.uniform(.2, .75) * w, rng.uniform(.2, .8) * h
        side = max(6, min(w, h) * rng.uniform(.015, .03))
        t = TYPES[rng.choice([0, 0, 1, 1, 2, 3])]
        tier = rng.choice('AABCC')
        p = dict(bbox=[round(x, 1), round(y, 1), round(x + side, 1), round(y + side, 1)], tier=tier,
                 lesion_probability=round(rng.uniform(.5, .95), 3))
        if tier in 'AB':
            p.update(group=GROUP[t], probability=round(rng.uniform(.8, .97), 3))
        if tier == 'A':
            p.update(type=t)
        preds.append(p)
    return dict(engine='tiered', analysis_status='ok', image_size=[w, h], lesion_count=n, predictions=preds,
                disclaimer='Kết quả chỉ mang tính tham khảo.',
                warnings=[dict(code='blurry', message='Ảnh hơi mờ: chụp lại khi tay giữ yên, đủ sáng.')],
                statement='Trên dữ liệu kiểm tra có nhãn, loại mụn được hiển thị đúng khoảng 92% (bộ ảnh lâm sàng, nhãn bác sĩ) '
                          'và 84% (bộ ảnh thường, nhãn chưa xác minh). Chưa kiểm định trên selfie có nhãn chuyên gia. '
                          'Kết quả chỉ để tham khảo chăm sóc da.')


def fake_predictions(w, h, n, status):
    rng = random.Random(n)
    preds = []
    for i in range(n):
        x, y = rng.uniform(.2, .75) * w, rng.uniform(.2, .8) * h
        side = max(6, min(w, h) * rng.uniform(.015, .03))
        t = TYPES[rng.choice([0, 0, 1, 1, 2, 3, 4])]
        p = round(rng.uniform(.35, .98), 3)
        alt = TYPES[(TYPES.index(t) + 1) % len(TYPES)]
        confident = p >= .6 and status == 'ok'
        preds.append(dict(bbox=[round(x, 1), round(y, 1), round(x + side, 1), round(y + side, 1)],
                          detection_confidence=round(rng.uniform(.5, .95), 3),
                          type_status='confident' if confident else 'uncertain',
                          top3=[dict(type=t, probability=p), dict(type=alt, probability=round((1 - p) * .7, 3))]))
    return preds


def fake_ai(jpeg):
    w, h = Image.open(io.BytesIO(jpeg)).size
    mode = MODE['ai']
    if mode == 'real':
        return REAL_AI(jpeg)
    if mode == 'tiered':
        return fake_tiered(w, h)
    if mode == 'c3':
        types = ['atrophic_scar'] * 7 + ['hypertrophic_scar'] * 2 + ['closed_comedo'] * 3
        return dict(engine='c3', analysis_status='ok', image_size=[w, h], predictions=[
            dict(type=code, score=0.9 - i * .01, bbox=[w * (.2 + i % 4 * .15), h * (.3 + i // 4 * .15),
                 w * (.23 + i % 4 * .15), h * (.33 + i // 4 * .15)]) for i, code in enumerate(types)])
    base = dict(image_size=[w, h], disclaimer='Kết quả chỉ mang tính tham khảo.')
    if mode == 'retake':
        return dict(base, analysis_status='retake_photo', lesion_count=None, predictions=[],
                    input_check=dict(passed=False, reasons=[dict(code='dark', message='Ảnh quá tối.')]))
    status = mode if mode in ('location_only', 'demo') else 'ok'
    n = {'many': 128, 'few': 2, 'empty': 0}.get(mode, 14)
    message = {'location_only': 'Ảnh khác ảnh huấn luyện nên chỉ hiển thị vị trí.',
               'demo': 'Chế độ thử nghiệm.'}.get(status)
    return dict(base, analysis_status=status, message=message, predictions=fake_predictions(w, h, n, status),
                lesion_count=n)


def fake_gemini(payload):
    if MODE['gemini'] == 'fail':
        raise ai_service.AIUpstreamError('preview failure')
    facts = json.loads(payload['contents'][0]['parts'][0]['text'].removeprefix(skin_recommendation_service.PROMPT))
    picks = [] if MODE['gemini'] == 'none' else facts['available_spa_services'][:3]
    if MODE['ai'] == 'c3' and MODE['gemini'] != 'none':
        catalog = facts['available_spa_services']
        picks = [catalog[i] for i in (0, 1, 4, 5)]  # Deliberately acne-first; the server must correct it.
    def matched_types(service):
        if MODE['ai'] == 'c3':
            return ['atrophic_scar' if 'sẹo lõm' in service['name'] else
                    'hypertrophic_scar' if 'sẹo lồi' in service['name'] else 'closed_comedo']
        return list(facts['customer_skin_findings']['type_counts'])[:1]
    summary = 'Ưu tiên chăm sóc vùng sẹo, kết hợp làm sạch vùng có mụn.' if MODE['ai'] == 'c3' else 'Các dịch vụ này có thể tham khảo cho nhóm mụn AI ghi nhận đủ tin cậy.'
    text = json.dumps(dict(summary=summary,
                           recommendations=[dict(service_id=s['service_id'],
                                                 matched_type_codes=matched_types(s),
                                                 reason='Có thể tham khảo để chăm sóc các vùng da cần lưu ý trong lần phân tích này.')
                                            for s in picks]), ensure_ascii=False)
    return {'candidates': [{'content': {'parts': [{'text': text}]}}]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=5078)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--cert', type=Path)
    parser.add_argument('--key', type=Path)
    args = parser.parse_args()
    if bool(args.cert) != bool(args.key):
        parser.error('--cert and --key must be supplied together')
    if args.host not in ('127.0.0.1', 'localhost') and not args.cert:
        parser.error('LAN phone testing requires a trusted HTTPS certificate (--cert and --key)')
    ssl_context = (str(args.cert), str(args.key)) if args.cert else None
    fixture = conftest.app.__wrapped__()
    app = next(fixture)
    upload = Path(__file__).resolve().parents[1] / '.test-tmp/skin-preview/uploads'
    upload.mkdir(parents=True, exist_ok=True)
    app.config.update(SKIN_ANALYSIS_ENABLED=True, SKIN_RECOMMENDATIONS_ENABLED=True, GEMINI_API_KEY='',
                      MAIL_SUPPRESS_SEND=True, SESSION_COOKIE_SECURE=bool(ssl_context), UPLOAD_FOLDER=str(upload),
                      AI_SKIN_URL=os.environ.get('AI_SKIN_URL', 'http://127.0.0.1:8008'))
    skin_analysis_service.call_ai = fake_ai
    ai_service.call_gemini = fake_gemini
    with app.app_context():
        category = DanhMucDichVu(name='Chăm sóc da', slug='skin-care')
        db.session.add(category)
        db.session.flush()
        names = ['Lấy nhân mụn chuẩn y khoa', 'Chăm sóc da mụn chuyên sâu với tên dịch vụ dài để kiểm tra xuống dòng',
                 'Làm sạch sâu lỗ chân lông', 'Massage thư giãn', 'Chăm sóc vùng sẹo lõm QA', 'Tư vấn chăm sóc sẹo lồi QA']
        services = [DichVu(tendv=n, gia=250000 + i * 100000, thoiluong=45 + i * 15, active=True,
                           category_id=category.id, mota='Dữ liệu kiểm thử giao diện local.') for i, n in enumerate(names)]
        db.session.add_all(services)
        db.session.commit()
        a, b, c = [s.madv for s in services[:3]]
    app.config['SKIN_SERVICE_MAP'] = json.dumps({'papule': [a, b], 'pustule': [b], 'closed_comedo': [c],
                                                 'open_comedo': [c]})

    @app.route('/__preview/session')
    def preview_session():
        # Only present in this loopback-only preview, never registered by create_app.
        session.clear()
        if request.args.get('customer') == '1':
            session.update(user_id=app.config['TEST_CUSTOMER_ID'], user_type='customer'); bind_session_version()
        return redirect('/skin-analysis')

    @app.route('/__preview/mode')
    def preview_mode():
        MODE.update({k: v for k, v in request.args.items() if k in MODE})
        skin_recommendation_service.reset()
        return jsonify(MODE)

    @app.route('/favicon.ico')
    def favicon():
        return '', 204

    try:
        # The disposable in-memory SQLite fixture shares one connection; serialize
        # preview requests so auth/chat reads cannot race an analysis transaction.
        app.run(host=args.host, port=args.port, ssl_context=ssl_context, debug=False, use_reloader=False, threaded=False)
    finally:
        fixture.close()


if __name__ == '__main__':
    main()
