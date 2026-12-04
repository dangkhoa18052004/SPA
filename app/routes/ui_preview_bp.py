"""Isolated UI concepts: illustrative content only, no database or provider calls."""
from flask import Blueprint, make_response, render_template

ui_preview_bp = Blueprint('ui_preview', __name__, url_prefix='/preview/ui')

SERVICES = (
    dict(id='facial', name='Chăm sóc da dịu nhẹ', category='face', label='Chăm sóc da',
         minutes=60, price=350000, description='Làm sạch, cấp ẩm và chăm sóc để làn da được nghỉ ngơi.', icon='face'),
    dict(id='massage', name='Massage thư giãn', category='body', label='Chăm sóc cơ thể',
         minutes=75, price=450000, description='Dành thời gian thả lỏng cơ thể sau những ngày bận rộn.', icon='leaf'),
    dict(id='hair', name='Gội đầu dưỡng sinh', category='hair', label='Chăm sóc tóc',
         minutes=45, price=250000, description='Làm sạch tóc, chăm sóc da đầu trong một nhịp nghỉ nhẹ nhàng.', icon='water'),
    dict(id='hydration', name='Chăm sóc da cấp ẩm', category='face', label='Chăm sóc da',
         minutes=75, price=420000, description='Một buổi chăm sóc tập trung vào làm sạch và dưỡng ẩm cho da.', icon='water'),
    dict(id='body', name='Chăm sóc cơ thể', category='body', label='Chăm sóc cơ thể',
         minutes=90, price=550000, description='Chăm sóc làn da cơ thể, kết hợp thời gian nghỉ ngơi thư thái.', icon='leaf'),
    dict(id='scalp', name='Chăm sóc tóc & da đầu', category='hair', label='Chăm sóc tóc',
         minutes=60, price=320000, description='Lựa chọn trọn vẹn hơn cho tóc và da đầu của bạn.', icon='face'),
)


def _page(screen):
    response = make_response(render_template('preview/ui.html', screen=screen, services=SERVICES))
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    response.headers['Cache-Control'] = 'no-store'
    return response


@ui_preview_bp.get('/')
def home():
    return _page('home')


@ui_preview_bp.get('/services')
def services():
    return _page('services')


@ui_preview_bp.get('/booking')
def booking():
    return _page('booking')
