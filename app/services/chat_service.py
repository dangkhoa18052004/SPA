from ..time_utils import vn_now
# app/services/chat_service.py
from ..extensions import db
from ..models import Hoithoai, TinNhan, NhanVien, KhachHang 
from sqlalchemy import desc, or_, func
from datetime import datetime, timezone

CSKH_ROLES = ['letan', 'manager', 'admin']
from ..time_utils import VIETNAM_TZ, to_vietnam


def _unread_counts(rows, sender):
    ids = [row[0].maht for row in rows]
    if not ids:
        return {}
    return dict(db.session.query(TinNhan.maht, func.count(TinNhan.matn)).filter(
        TinNhan.maht.in_(ids), sender.isnot(None), TinNhan.da_doc.is_(False)
    ).group_by(TinNhan.maht).all())


def require_active(user, user_type):
    if user is None or user_type not in ('staff', 'customer'):
        raise PermissionError('Cần đăng nhập để xem hội thoại')
    if user_type == 'staff' and not user.trangthai or user_type == 'customer' and user.trangthai != 'active':
        raise PermissionError('Tài khoản đã ngừng hoạt động')

def get_conversations_for_user(user, user_type):
    """
    Lấy danh sách hội thoại.
    """
    require_active(user, user_type)
    convs_query = None
    conversations_list = []
    
    if user_type == 'customer':
        convs_query = db.session.query(
            Hoithoai,
            NhanVien.hoten.label("staff_name"),
            NhanVien.anhnhanvien.label("staff_avatar")
        ).outerjoin(
            NhanVien, Hoithoai.manv == NhanVien.manv
        ).filter(
            Hoithoai.makh == user.makh
        )
        
        user_conversations = convs_query.order_by(desc(Hoithoai.tin_nhan_cuoi_thoi_gian).nullslast(), Hoithoai.maht.desc()).all()
        counts = _unread_counts(user_conversations, TinNhan.nguoigui_manv)
        
        for conv, staff_name, staff_avatar_file in user_conversations:
            unread_count = counts.get(conv.maht, 0)

            last_msg_time = None
            if conv.tin_nhan_cuoi_thoi_gian:
                utc_time = to_vietnam(conv.tin_nhan_cuoi_thoi_gian, source=VIETNAM_TZ)
                vietnam_time = utc_time.astimezone(VIETNAM_TZ)
                last_msg_time = vietnam_time.isoformat()

            conversations_list.append({
                "maht": conv.maht,
                "staff_name": staff_name or "Hỗ trợ",
                "staff_avatar": staff_avatar_file,
                "last_message": conv.tin_nhan_cuoi_noi_dung,
                "last_message_time": last_msg_time,
                "unread_count": unread_count
            })
            
    elif user_type == 'staff':
        base_query = db.session.query(
            Hoithoai,
            KhachHang.hoten.label("customer_name"),
            KhachHang.anhdaidien.label("customer_avatar")
        ).outerjoin(
            KhachHang, Hoithoai.makh == KhachHang.makh
        )
        
        if user.role in CSKH_ROLES:
            convs_query = base_query
        elif user.role == 'staff':
            convs_query = base_query.filter(Hoithoai.manv == user.manv)
        else:
            return []
            
        user_conversations = convs_query.order_by(desc(Hoithoai.tin_nhan_cuoi_thoi_gian).nullslast(), Hoithoai.maht.desc()).all()
        counts = _unread_counts(user_conversations, TinNhan.nguoigui_makh)
        assigned_ids = {row[0].manv for row in user_conversations if row[0].manv}
        staff_names = dict(db.session.query(NhanVien.manv, NhanVien.hoten).filter(NhanVien.manv.in_(assigned_ids)).all()) if assigned_ids else {}

        for conv, customer_name, customer_avatar_file in user_conversations:
            unread_count = counts.get(conv.maht, 0)

            last_msg_time = None
            if conv.tin_nhan_cuoi_thoi_gian:
                utc_time = to_vietnam(conv.tin_nhan_cuoi_thoi_gian, source=VIETNAM_TZ)
                vietnam_time = utc_time.astimezone(VIETNAM_TZ)
                last_msg_time = vietnam_time.isoformat()

            conversations_list.append({
                "maht": conv.maht,
                "customer_name": customer_name or "Khách vãng lai",
                "customer_avatar": customer_avatar_file,
                "assigned_staff_id": conv.manv,
                "assigned_staff_name": staff_names.get(conv.manv),
                "last_message": conv.tin_nhan_cuoi_noi_dung,
                "last_message_time": last_msg_time,
                "unread_count": unread_count
            })
            
    return conversations_list

def get_messages_for_conversation(conversation_id, user, user_type):
    """
    Lấy tin nhắn.
    ✅ FIX: Convert timezone và đánh dấu đã đọc
    """
    require_active(user, user_type)
    conversation = Hoithoai.query.get(conversation_id)
    if not conversation:
        raise PermissionError("Không tìm thấy hội thoại")

    if user_type == 'customer':
        if conversation.makh != user.makh:
            raise PermissionError("Bạn không có quyền xem hội thoại này")
    elif user_type == 'staff':
        if user.role in CSKH_ROLES: 
            pass 
        elif user.role == 'staff':
            if conversation.manv != user.manv:
                raise PermissionError("Bạn không có quyền xem hội thoại này")
        else:
            raise PermissionError("Bạn không có quyền truy cập chức năng chat")
                
    if user_type == 'staff':
        db.session.query(TinNhan).filter(
            TinNhan.maht == conversation_id,
            TinNhan.nguoigui_makh != None,
            TinNhan.da_doc == False       
        ).update({"da_doc": True}, synchronize_session=False)
        
    elif user_type == 'customer':
        db.session.query(TinNhan).filter(
            TinNhan.maht == conversation_id,
            TinNhan.nguoigui_manv != None,
            TinNhan.da_doc == False        
        ).update({"da_doc": True}, synchronize_session=False)
    
    db.session.commit()

    messages_query = TinNhan.query.filter_by(maht=conversation_id).order_by(TinNhan.thoigiangui.asc()).all()
    
    messages = []
    for msg in messages_query:
        utc_time = to_vietnam(msg.thoigiangui, source=VIETNAM_TZ)
        vietnam_time = utc_time.astimezone(VIETNAM_TZ)
        
        if user_type == 'staff':
            messages.append({
                "matn": msg.matn, 
                "noidung": msg.noidung, 
                "thoigian": vietnam_time.isoformat(),  
                "is_from_staff": msg.nguoigui_manv is not None,
                "sender_staff_id": msg.nguoigui_manv,
            })
        else:
            messages.append({
                "matn": msg.matn, 
                "noidung": msg.noidung, 
                "thoigiangui": vietnam_time.isoformat(),  
                "is_customer": msg.nguoigui_makh is not None
            })

    return messages, conversation 

def send_message_as_user(conversation, noidung, user, user_type):
    """
    Gửi tin nhắn.
    """
    # Database timestamps are UTC; both web clients convert to Vietnam time on read.
    vietnam_now = vn_now()
    
    new_message = TinNhan(
        maht=conversation.maht, 
        noidung=noidung,
        thoigiangui=vietnam_now, 
        da_doc=False 
    )
    is_customer = False
    
    if user_type == 'customer':
        new_message.nguoigui_makh = user.makh
        is_customer = True
    else:
        new_message.nguoigui_manv = user.manv
        is_customer = False

    db.session.add(new_message)
    
    conversation.tin_nhan_cuoi_noi_dung = noidung[:150] 
    conversation.tin_nhan_cuoi_thoi_gian = vietnam_now  
    conversation.tin_nhan_cuoi_la_khach_gui = is_customer
    
    return new_message
