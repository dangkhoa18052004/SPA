"""Read-only review for historical pending appointments; never converts records.

Run with an explicit database URL, after reviewing access to that database:
python scripts/audit_pending_bookings.py --database-url sqlite:///absolute/path/copy.db
"""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app import create_app
from app.extensions import db
from app.models import LichHen, AppointmentStatus
from app.services.appointment_service import calculate_total_duration, check_staff_availability


def audit_pending():
    rows = []
    for apt in LichHen.query.filter_by(trangthai=AppointmentStatus.PENDING).order_by(LichHen.malh):
        duration = calculate_total_duration([d.madv for d in apt.chitiet])
        if apt.manv:
            available, conflicts, reason = check_staff_availability(apt.manv, apt.ngaygio, duration, exclude_malh=apt.malh)
        else:
            available, conflicts, reason = False, [], 'missing_staff'
        rows.append(dict(appointment_id=apt.malh, start=apt.ngaygio.isoformat(), can_confirm=available, reason=reason, conflicts=conflicts))
    return rows


if __name__ == '__main__':
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database-url', required=True)
    args = parser.parse_args()
    app = create_app(dict(SQLALCHEMY_DATABASE_URI=args.database_url, TESTING=True))
    with app.app_context():
        if db.engine.dialect.name == 'postgresql':
            db.session.execute(text('SET TRANSACTION READ ONLY'))
        elif db.engine.dialect.name == 'sqlite':
            db.session.execute(text('PRAGMA query_only = ON'))
        else:
            parser.error('Only SQLite/PostgreSQL are supported')
        try:
            print(json.dumps(audit_pending(), ensure_ascii=False, default=str, indent=2))
        finally:
            db.session.rollback()
