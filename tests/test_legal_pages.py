"""FIX-06: /terms và /privacy được trang đăng ký dẫn tới, phải trả nội dung thật (không 404)."""
import pytest


@pytest.mark.parametrize('path, heading, must_contain', [
    ('/terms', 'Điều khoản dịch vụ', ['Đặt lịch, check-in và hủy lịch', 'giờ Việt Nam', 'href="/privacy"']),
    ('/privacy', 'Chính sách bảo mật', ['Nghị định 13/2023/NĐ-CP', 'Ảnh soi da', 'href="/terms"']),
])
def test_legal_page_renders(client, path, heading, must_contain):
    res = client.get(path)
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert f'<h1>{heading}</h1>' in html
    for text in must_contain:
        assert text in html


def test_register_page_links_to_legal_pages(client):
    html = client.get('/auth/register').get_data(as_text=True)
    assert 'href="/terms"' in html and 'href="/privacy"' in html
