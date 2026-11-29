import importlib.util
from datetime import datetime
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, event, text
from app.extensions import db
from app.models import (DanhGia, DanhGiaDichVu, DichVu, LichHen, ChiTietLichHen,
                        KhachHang, ReviewReply, Hoithoai, TinNhan, NhanVien, CaLam)
from app.operations_models import BranchMembership, Branch
from app.services import review_service, chat_service
from test_attendance_payroll import operations  # noqa: F401


@pytest.fixture
def review(app):
    with app.app_context():
        service = DichVu(tendv='Review service', gia=100000, active=True)
        appointment = LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'], ngaygio=datetime(2026, 11, 28, 9), trangthai='completed')
        db.session.add_all([service, appointment]); db.session.flush()
        db.session.add(ChiTietLichHen(malh=appointment.malh, madv=service.madv))
        review = DanhGia(malh=appointment.malh, makh=appointment.makh, manv=appointment.manv, rating=2, comment='Customer feedback',
                        service_links=[DanhGiaDichVu(madv=service.madv)], reply=ReviewReply(staff_id=app.config['TEST_ADMIN_ID'], content='Official reply'))
        db.session.add(review); db.session.commit()
        return dict(id=review.madg, service=service.madv, staff=appointment.manv)


def test_moderation_hide_restore_and_delete(app, client, admin_auth_headers, staff_auth_headers, customer_auth_headers, review, operations):
    url = f"/api/reviews/manage/{review['id']}"
    for headers in (staff_auth_headers, customer_auth_headers):
        assert client.put(url, headers=headers, json={'hidden': True}).status_code == 403
        assert client.delete(url, headers=headers).status_code == 403
    assert client.put(url, headers=admin_auth_headers, json={'hidden': 'true'}).status_code == 400
    assert client.put(url, headers=operations['manager_headers'], json={'hidden': True}).status_code == 200
    assert client.get(f"/api/services/{review['service']}/reviews").json['total'] == 0
    assert client.get(f"/api/reviews/staff/{review['staff']}").json['stats']['total_reviews'] == 0
    assert client.get('/api/reviews/manage?visibility=hidden', headers=admin_auth_headers).json['total'] == 1
    with app.app_context():
        assert review['staff'] not in review_service.rating_summary()
    assert client.put(url, headers=admin_auth_headers, json={'hidden': False}).status_code == 200
    assert client.get(f"/api/services/{review['service']}/reviews").json['total'] == 1
    assert client.delete(url, headers=operations['manager_headers']).status_code == 200
    with app.app_context():
        assert db.session.get(DanhGia, review['id']) is None
        assert ReviewReply.query.count() == DanhGiaDichVu.query.count() == 0
        assert LichHen.query.count() == 1


def test_review_query_cost_is_bounded(app, client, admin_auth_headers):
    with app.app_context():
        for i in range(20):
            customer = KhachHang(hoten=f'Customer {i}', taikhoan=f'review-perf-{i}', matkhau='hash', trangthai='active')
            service = DichVu(tendv=f'Service {i}', gia=100000, active=True, anhdichvu=b'large-image'*10000)
            db.session.add_all([customer, service]); db.session.flush()
            appointment = LichHen(makh=customer.makh, manv=app.config['TEST_STAFF_ID'], ngaygio=datetime(2026,11,28,9), trangthai='completed')
            db.session.add(appointment); db.session.flush()
            db.session.add(ChiTietLichHen(malh=appointment.malh, madv=service.madv))
            db.session.add(DanhGia(malh=appointment.malh, makh=customer.makh, manv=appointment.manv, rating=5, service_links=[DanhGiaDichVu(madv=service.madv)]))
        db.session.commit(); db.session.remove()
        statements=[]
        def capture(conn, cursor, statement, parameters, context, executemany): statements.append(statement)
        event.listen(db.engine, 'before_cursor_execute', capture)
        try:
            response = client.get('/api/reviews/manage', headers=admin_auth_headers)
        finally: event.remove(db.engine, 'before_cursor_execute', capture)
        assert response.status_code == 200 and response.json['total'] == 20
        assert len(statements) <= 10, len(statements)
        assert not any('anhdichvu' in s.lower() for s in statements)


def test_bulk_branch_membership_preserves_rights_and_is_idempotent(app, client, admin_auth_headers, staff_auth_headers, operations):
    url = f"/api/admin/branches/{operations['branch']}/members"
    assert client.post(url, headers=staff_auth_headers, json={'all_active':True,'reason':'Test bulk'}).status_code == 403
    first = client.post(url, headers=admin_auth_headers, json={'all_active':True,'reason':'Test bulk'})
    assert first.status_code == 200
    assert client.post(url, headers=admin_auth_headers, json={'all_active':True,'reason':'Test again'}).json['added'] == 0
    with app.app_context():
        rows = BranchMembership.query.filter_by(branch_id=operations['branch']).all()
        assert {m.staff_id for m in rows} == {s.manv for s in NhanVien.query.filter_by(trangthai=True)}
        assert db.session.get(BranchMembership, (operations['branch'],operations['manager'])).can_manage
        assert not db.session.get(BranchMembership, (operations['branch'],app.config['TEST_ADMIN_ID'])).can_manage
    other_url = f"/api/admin/branches/{operations['other']}/members"
    assert client.post(other_url, headers=admin_auth_headers, json={'staff_ids':[operations['staff'],99999],'reason':'Test atomic'}).status_code == 400
    with app.app_context(): assert BranchMembership.query.filter_by(branch_id=operations['other']).count() == 0


def test_multiple_branches_require_explicit_shift_branch(app, client, admin_auth_headers, operations):
    body = dict(ngay='2026-12-01', giobatdau='09:00', gioketthuc='12:00')
    assert client.post('/api/admin/shifts', headers=admin_auth_headers, json=body).status_code == 400
    body['branch_id'] = operations['other']
    assert client.post('/api/admin/shifts', headers=admin_auth_headers, json=body).status_code == 201
    with app.app_context(): assert CaLam.query.filter_by(ngay=datetime(2026,12,1).date()).one().branch_id == operations['other']


def test_incremental_chat_avoids_history_and_write_on_idle_poll(app, client, staff_auth_headers, monkeypatch):
    with app.app_context():
        conversation = Hoithoai(makh=app.config['TEST_CUSTOMER_ID'],manv=app.config['TEST_STAFF_ID'])
        db.session.add(conversation);db.session.flush()
        messages = [TinNhan(maht=conversation.maht,nguoigui_makh=conversation.makh,noidung=f'Text {i}',da_doc=False) for i in range(100)]
        db.session.add_all(messages);db.session.commit()
        conversation_id,last_id=conversation.maht,messages[-1].matn
    url = f'/api/chat/conversations/{conversation_id}/messages'
    assert len(client.get(url,headers=staff_auth_headers).json['messages']) == 100
    def no_commit(): raise AssertionError('Idle polling must not commit')
    monkeypatch.setattr(db.session,'commit',no_commit)
    assert client.get(url+f'?after_id={last_id}',headers=staff_auth_headers).json['messages'] == []
    assert len(client.get(url+f'?after_id={last_id-1}',headers=staff_auth_headers).json['messages']) == 1
    assert client.get(url+'?after_id=bad',headers=staff_auth_headers).status_code == 400
    monkeypatch.undo()
    def no_history(*args,**kwargs): raise AssertionError('Sending must not reload history')
    monkeypatch.setattr(chat_service,'get_messages_for_conversation',no_history)
    assert client.post(url,headers=staff_auth_headers,json={'noidung':'Reply'}).status_code == 201


def test_visibility_migration_preserves_existing_reviews():
    spec=importlib.util.spec_from_file_location('visibility_migration',Path('migrations/versions/20261128_0032_review_visibility.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    engine=create_engine('sqlite://')
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE danhgia (madg INTEGER PRIMARY KEY, comment TEXT)'))
        connection.execute(text("INSERT INTO danhgia VALUES (1, 'Keep feedback')"))
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade()
            assert connection.execute(text('SELECT comment,hidden FROM danhgia')).one() == ('Keep feedback',0)
            module.downgrade()
            assert connection.execute(text('SELECT comment FROM danhgia')).scalar() == 'Keep feedback'
    engine.dispose()
