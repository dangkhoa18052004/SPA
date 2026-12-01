"""SQL/payload bounds, not timing thresholds tied to a particular CI machine."""
from datetime import datetime, timedelta
from sqlalchemy import event

from app.extensions import db
from app.models import LichHen, HoaDon, DichVu, ChiTietLichHen


def test_appointment_page_queries_are_batched(app, client, customer_auth_headers):
    with app.app_context():
        service = DichVu(tendv='Synthetic service', gia=100000, thoiluong=30, active=True)
        db.session.add(service)
        db.session.flush()
        for index in range(101):
            apt = LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'],
                ngaygio=datetime(2026, 12, 15, 9) + timedelta(days=index), trangthai='confirmed')
            db.session.add(apt)
            db.session.flush()
            db.session.add(ChiTietLichHen(malh=apt.malh, madv=service.madv))
            db.session.add(HoaDon(malh=apt.malh, makh=apt.makh, manv=apt.manv, tongtien=100000, trangthai='Chưa thanh toán'))
        db.session.commit()
        engine = db.engine
    queries = []
    def record(_connection, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().upper().startswith('SELECT'):
            queries.append(statement)
    event.listen(engine, 'before_cursor_execute', record)
    try:
        first = client.get('/api/appointments/my-appointments?page_size=1', headers=customer_auth_headers)
        single = len(queries)
        queries.clear()
        many = client.get('/api/appointments/my-appointments?page_size=100', headers=customer_auth_headers)
        assert len(queries) <= single + 1
    finally:
        event.remove(engine, 'before_cursor_execute', record)
    assert first.status_code == many.status_code == 200
    assert first.json['total'] == many.json['total'] == 101
    assert len(many.json['appointments']) == 100
    last = client.get('/api/appointments/my-appointments?page_size=100&page=2', headers=customer_auth_headers)
    assert len(last.json['appointments']) == 1
    assert last.json['appointments'][0]['malh'] not in {row['malh'] for row in many.json['appointments']}
    assert client.get('/api/appointments/my-appointments?date=2026-12-15', headers=customer_auth_headers).json['total'] == 1
    assert client.get('/api/appointments/my-appointments?status=completed', headers=customer_auth_headers).json['total'] == 0
    for query in ('page=0', 'page_size=101', 'date=wrong', 'status=alien'):
        assert client.get('/api/appointments/my-appointments?' + query, headers=customer_auth_headers).status_code == 400
