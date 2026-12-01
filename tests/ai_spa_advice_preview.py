"""Loopback-only advice preview: disposable SQLite, real read tools, fake Gemini.

python tests/ai_spa_advice_preview.py --port 5079
Open /services as a visitor, or /__preview/session?customer=1 to test member prices.
No real provider key, AI calls, customer database, mail or payments are used.
"""
import argparse
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
import sys
import unicodedata

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import conftest
from app.services.auth_session_service import bind_session_version
from flask import redirect, request, session
from app.extensions import db
from app.models import DichVu
from app.services import ai_service, package_service, service_pricing


def _fold(value):
    return ''.join(c for c in unicodedata.normalize('NFD',value.lower().replace('đ','d')) if unicodedata.category(c)!='Mn')


def fake_gemini(payload):
    last=payload['contents'][-1]['parts']
    results=[part['functionResponse'] for part in last if 'functionResponse' in part]
    if not results:
        question=_fold(' '.join(part.get('text','') for part in last))
        names=[]
        if any(word in question for word in ['giam gia','uu dai']): names.append('get_current_promotions_tool')
        if any(word in question for word in ['goi','lieu trinh']): names.append('get_packages_tool')
        if any(word in question for word in ['dia chi','gio mo','lien he']): names.append('get_spa_information_tool')
        if any(word in question for word in ['thanh vien','diem','voucher']): names.append('get_loyalty_information_tool')
        if not names: names=['get_available_services_tool']
        return {'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':name,'args':{}}} for name in names]}}]}
    fmt=lambda amount: f'{int(Decimal(str(amount))):,}'.replace(',','.')+'đ'
    lines=[]
    for item in results:
        result=item['response']['result'];name=item['name']
        if not result.get('ok'):
            lines.append(result.get('message','Chưa lấy được dữ liệu.'));continue
        if name in ('get_available_services_tool','get_current_promotions_tool'):
            for service in result['services'][:3]:
                lines.append(f"- **{service['tendv']}**: {fmt(service['gia_vnd'])}, {service['thoiluong_phut']} phút (giá gốc {fmt(service['gia_goc_vnd'])}). [Xem dịch vụ]({service['detail_url']}) · [Đặt lịch]({service['booking_url']})")
            if not result['services']:lines.append('Hiện chưa có dịch vụ phù hợp với bộ lọc.')
        elif name=='get_packages_tool':
            for package in result['packages'][:3]:
                lines.append(f"- **{package['tengoi']}**: {fmt(package['giagoi_vnd'])}, {package['total_sessions']} buổi, thời hạn {package['validity_months']} tháng. Giá lẻ hiện tại cùng số buổi: {fmt(package['current_single_services_total_vnd'])}. [Xem gói]({package['detail_url']})")
            lines.append('Bạn có thể cân nhắc dịch vụ lẻ hoặc gói theo nhu cầu và ngân sách; việc mua gói do bạn xác nhận trên trang gói.')
        elif name=='get_spa_information_tool':
            lines.extend(f"- **{location['name']}**: {location['address']}; {location['phone_display']}; {location['hours']}." for location in result['locations'])
            lines.append('[Địa chỉ và liên hệ](/#contact)')
        elif name=='get_loyalty_information_tool':
            lines.append(f"Chương trình hiện tại: mỗi {fmt(result['rules']['earn_amount_unit'])} được {result['rules']['earn_points']} điểm khi khoản thanh toán đủ điều kiện. [Xem thành viên](/profile#loyalty)")
    return {'candidates':[{'content':{'role':'model','parts':[{'text':'\n'.join(lines)}]}}]}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=5079);args=parser.parse_args()
    fixture=conftest.app.__wrapped__();app=next(fixture)
    app.config.update(SESSION_COOKIE_SECURE=False,GEMINI_API_KEY='mock-only',AI_CHAT_JOBS_ENABLED=False,MAIL_SUPPRESS_SEND=True)
    ai_service.call_gemini=fake_gemini
    with app.app_context():
        now=service_pricing.vn_now()
        service=DichVu(tendv='Massage thư giãn',gia=300000,thoiluong=60,active=True,mota='Thư giãn cơ thể sau ngày làm việc.',
            discount_rules=service_pricing.validate_rules([
                dict(percent='10',starts_at=(now-timedelta(days=1)).isoformat(),ends_at=(now+timedelta(days=7)).isoformat(),tier_codes=None),
                dict(percent='20',starts_at=(now-timedelta(days=1)).isoformat(),ends_at=None,tier_codes=['member'])]))
        acne=DichVu(tendv='Chăm sóc da cơ bản',gia=450000,thoiluong=45,active=True,mota='Làm sạch và dưỡng ẩm da.')
        db.session.add_all([service,acne]);db.session.flush()
        package_service.save_package(dict(tengoi='Massage 5 buổi',giagoi=1300000,validity_months=6,
            mota='Gói chăm sóc theo buổi.',items=[dict(madv=service.madv,total_sessions=5)]))
        db.session.commit()
    @app.get('/__preview/session')
    def preview_session():
        session.clear()
        if request.args.get('customer')=='1':session.update(user_id=app.config['TEST_CUSTOMER_ID'],user_type='customer'); bind_session_version()
        return redirect('/services')
    @app.get('/favicon.ico')
    def favicon():return '',204
    try:app.run(host='127.0.0.1',port=args.port,debug=False,use_reloader=False,threaded=False)
    finally:fixture.close()


if __name__=='__main__':main()
