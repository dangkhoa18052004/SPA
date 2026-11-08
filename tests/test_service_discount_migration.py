from sqlalchemy import create_engine, inspect, text
from test_fresh_migration import db_url, make_app, _cli  # noqa: F401


def test_discount_migration_does_not_backfill_legacy_prices(db_url, make_app):
    app = make_app(db_url)
    _cli(app, 'upgrade', '20261108_0030')
    engine = create_engine(db_url)
    with engine.begin() as c:
        c.execute(text("INSERT INTO chucvu (macv,tencv,dongiagio) VALUES (41,'Keep',0)"))
        c.execute(text("INSERT INTO nhanvien (manv,hoten,taikhoan,matkhau,macv,role,trangthai) VALUES (41,'Keep','keep','hash',41,'admin',true)"))
        c.execute(text("INSERT INTO khachhang (makh,hoten,taikhoan,matkhau) VALUES (41,'Keep customer','keep-customer','hash')"))
        c.execute(text("INSERT INTO dichvu (madv,tendv,gia,active) VALUES (41,'Legacy service',200000,true)"))
        c.execute(text("INSERT INTO lichhen (malh,makh,manv,ngaygio,trangthai) VALUES (41,41,41,'2026-01-01 09:00:00','completed')"))
        c.execute(text("INSERT INTO chitietlichhen (malh,madv) VALUES (41,41)"))
        c.execute(text("INSERT INTO hoadon (mahd,makh,manv,malh,tongtien,payable_amount,trangthai) VALUES (41,41,41,41,200000,200000,'Chưa thanh toán')"))
        c.execute(text("INSERT INTO chitiethoadon (macthd,mahd,madv,soluong,dongia,thanhtien) VALUES (41,41,41,1,200000,200000)"))
    _cli(app, 'upgrade')
    with engine.connect() as c:
        for table, column in [('dichvu','discount_rules'),('chitietlichhen','price_snapshot'),('chitiethoadon','price_snapshot')]:
            assert c.execute(text('SELECT ' + column + ' FROM ' + table)).scalar() is None
        assert c.execute(text('SELECT gia FROM dichvu WHERE madv=41')).scalar() == 200000
        assert c.execute(text('SELECT dongia,thanhtien FROM chitiethoadon WHERE macthd=41')).one() == (200000,200000)
    _cli(app, 'downgrade', '20261108_0030')
    with engine.connect() as c:
        assert 'discount_rules' not in {x['name'] for x in inspect(c).get_columns('dichvu')}
        assert c.execute(text('SELECT dongia FROM chitiethoadon WHERE macthd=41')).scalar() == 200000
    _cli(app, 'upgrade')
    engine.dispose()
