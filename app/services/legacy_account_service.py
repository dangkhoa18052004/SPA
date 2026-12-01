"""Bounded audit/remediation of known phone-number passwords. No provider calls."""
import secrets

import click
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..models import KhachHang


def register_commands(app):
    @app.cli.command('retire-default-passwords')
    @click.option('--after-id', type=click.IntRange(0), default=0, show_default=True)
    @click.option('--batch-size', type=click.IntRange(1, 100), default=20, show_default=True)
    @click.option('--customer-id', type=click.IntRange(1), multiple=True, help='Explicit targets required with --apply.')
    @click.option('--apply', 'apply_changes', is_flag=True, help='Mutate only the explicitly selected IDs.')
    def retire_default_passwords(after_id, batch_size, customer_id, apply_changes):
        if apply_changes and not customer_id:
            raise click.UsageError('--apply requires at least one --customer-id; review the dry run first.')
        query = KhachHang.query.filter(KhachHang.makh > after_id)
        if customer_id:
            query = query.filter(KhachHang.makh.in_(customer_id))
        ids = [row[0] for row in query.with_entities(KhachHang.makh).order_by(KhachHang.makh).limit(batch_size)]
        db.session.rollback()
        matched = []
        for record_id in ids:
            user = db.session.execute(db.select(KhachHang).filter_by(makh=record_id).with_for_update()).scalar_one()
            if user.sdt and check_password_hash(user.matkhau, user.sdt):
                matched.append(record_id)
                if apply_changes:
                    user.matkhau = generate_password_hash(secrets.token_urlsafe(48))
                    user.trangthai = 'offline_blocked' if user.trangthai == 'blocked' else 'offline'
                    user.resettoken = user.resettokenexpire = user.otp_code = user.otp_expire = None
            if apply_changes:
                db.session.commit()  # Also revokes every old session through auth_version.
            else:
                db.session.rollback()
        click.echo(f'mode={"apply" if apply_changes else "dry-run"} scanned={len(ids)} matched={len(matched)}')
        click.echo('matched_ids=' + ','.join(map(str, matched)))
        click.echo(f'next_after_id={ids[-1] if ids else after_id}')
