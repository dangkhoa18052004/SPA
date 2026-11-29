"""Public contact information shared by the website and the spa assistant."""
LOCATIONS = (
    dict(name='Bin SPA CS1', address='Nhơn Đức, Nhà Bè, Thành phố Hồ Chí Minh, Việt Nam',
         phone='0387829152', phone_display='038 782 9152',
         hours='09:30 - 24:00 (60 phút cuối lúc 23:00)', map_url='https://maps.app.goo.gl/5c5GRPvKV5mMzFgL6'),
    dict(name='Bin SPA CS2', address='236 Đ. Lê Văn Sỹ, Phường 1, Tân Bình, Thành phố Hồ Chí Minh, Việt Nam',
         phone='02835210670', phone_display='028 352 10670',
         hours='09:00 - 22:30 (60 phút cuối lúc 21:00)', map_url='https://maps.app.goo.gl/ceXHdBd4nRAr6Yqh7'),
)


def public_locations():
    return [dict(location) for location in LOCATIONS]
