"""Spa-written health advice per service, filled for the existing catalogue.

Services are matched by name without accents or case, and only while their advice is empty, so the
same migration fills local and production catalogues even when their ids differ. A service whose name
is not listed gets the general advice, so every existing service has one; staff edit it in the admin.
"""
import re
import unicodedata

from alembic import op
import sqlalchemy as sa

revision = '20261223_0041'
down_revision = '20261220_0040'
branch_labels = None
depends_on = None

GENERAL = ('Hãy báo kỹ thuật viên trước buổi làm nếu bạn đang mang thai, cho con bú, dị ứng mỹ phẩm hoặc tinh dầu, '
           'có bệnh da, vết thương hở, đang dùng thuốc điều trị hoặc vừa làm thủ thuật thẩm mỹ để được tư vấn phù hợp.')

_MASSAGE = ('Người đang mang thai nên chọn Massage Bầu Thư Giãn thay cho dịch vụ này. Báo kỹ thuật viên nếu có bệnh tim mạch, '
            'huyết áp, giãn tĩnh mạch, chấn thương, vết thương hở hoặc dị ứng tinh dầu.')
_DEEP_MASSAGE = ('Không phù hợp với người đang mang thai, loãng xương, thoát vị đĩa đệm, chấn thương cơ xương khớp, vừa phẫu thuật '
                 'hoặc đang dùng thuốc chống đông. Báo kỹ thuật viên ngay nếu thấy đau.')
_HEAT = ('Không phù hợp với người đang mang thai, có bệnh tim mạch, huyết áp cao, tiểu đường giảm cảm giác, giãn tĩnh mạch, '
         'da đang viêm, có vết thương hở hoặc dị ứng thảo dược. Báo ngay nếu thấy quá nóng.')
_NAIL = ('Không thực hiện khi móng hoặc da quanh móng đang viêm, nhiễm nấm hoặc có vết thương hở. Báo trước nếu dị ứng sơn gel, '
         'keo hoặc hóa chất làm móng; người đang mang thai nên báo để hạn chế hóa chất có mùi mạnh.')
_HAIR = ('Không thực hiện khi da đầu đang viêm, nhiễm nấm hoặc có vết thương hở. Báo trước nếu dị ứng sản phẩm tóc; '
         'người đang mang thai hoặc cho con bú nên báo để kỹ thuật viên chọn sản phẩm và nhiệt độ phù hợp.')
_ACNE = ('Báo trước nếu bạn đang dùng thuốc trị mụn (isotretinoin, retinoid, kháng sinh), dị ứng mỹ phẩm, đang mang thai hoặc '
         'cho con bú để kỹ thuật viên chọn sản phẩm phù hợp. Mụn viêm nặng, mụn bọc hoặc da có vết thương hở nên gặp bác sĩ da liễu trước.')
_EXTRACTION = ('Không lấy nhân trên mụn viêm, mụn mủ, mụn bọc hoặc vùng da có vết thương hở. Người đang dùng isotretinoin, '
               'thuốc chống đông hoặc da dễ để lại sẹo cần báo trước; người đang mang thai, cho con bú nên báo để chọn sản phẩm làm dịu phù hợp.')
_GENTLE = ('Dịch vụ dịu nhẹ, phù hợp với đa số làn da. Báo trước nếu dị ứng mỹ phẩm, đang dùng thuốc điều trị da, '
           'đang mang thai hoặc cho con bú để kỹ thuật viên kiểm tra thành phần sản phẩm.')
_PEEL = ('Không phù hợp với người đang mang thai, cho con bú, đang dùng isotretinoin hoặc retinoid, da đang viêm, có vết thương hở, '
         'bỏng nắng hoặc vừa làm laser, waxing. Cần đánh giá da trước khi làm.')
_LASER = ('Không phù hợp với người đang mang thai, cho con bú, đang dùng isotretinoin hoặc thuốc tăng nhạy cảm ánh sáng, '
          'da đang viêm, có vết thương hở hoặc vừa đi nắng nhiều. Cần bác sĩ đánh giá trước khi làm.')
_NEEDLE = ('Không phù hợp với người đang mang thai, cho con bú, đang dùng isotretinoin hoặc thuốc chống đông, có rối loạn đông máu, '
           'sẹo lồi, mụn viêm hoặc nhiễm trùng da vùng điều trị. Cần bác sĩ khám và lập phác đồ trước khi làm.')
_PROCEDURE = ('Thủ thuật xâm lấn: không phù hợp với người đang mang thai, cho con bú, đang dùng thuốc chống đông hoặc isotretinoin, '
              'có rối loạn đông máu, cơ địa sẹo lồi hoặc nhiễm trùng da vùng điều trị. Chỉ thực hiện sau khi bác sĩ khám và chỉ định.')
_RF = ('Không phù hợp với người đang mang thai, có máy tạo nhịp tim hoặc thiết bị điện tử cấy ghép, cấy ghép kim loại vùng điều trị, '
       'động kinh, da đang viêm hoặc có vết thương hở. Người vừa tiêm filler, botox nên chờ theo hướng dẫn của bác sĩ.')

ADVICE = {
    'Massage body thư giãn': _MASSAGE,
    'Chăm sóc da mặt cơ bản': ('Phù hợp với đa số làn da. Báo trước nếu bạn dị ứng mỹ phẩm, đang dùng thuốc trị mụn (isotretinoin, retinoid), '
                               'da đang kích ứng hoặc có vết thương hở; người đang mang thai, cho con bú nên báo để chọn sản phẩm phù hợp.'),
    'Spa chân': ('Không thực hiện khi bàn chân có vết thương hở, nấm hoặc nhiễm trùng. Người tiểu đường, giãn tĩnh mạch hoặc đang mang thai '
                 'cần báo trước để điều chỉnh nhiệt độ nước và lực massage.'),
    'Làm nail': _NAIL,
    'Chăm sóc cơ thể': ('Người đang mang thai, cho con bú, có bệnh tim mạch, huyết áp hoặc dị ứng mỹ phẩm, tinh dầu cần báo trước để điều chỉnh '
                        'sản phẩm và kỹ thuật. Không thực hiện trên vùng da có vết thương hở.'),
    'Gội đầu thư giản': ('Phù hợp với đa số khách, kể cả người đang mang thai nếu tư thế nằm thoải mái. Báo trước nếu da đầu đang viêm, '
                         'có vết thương hoặc dị ứng dầu gội, tinh dầu.'),
    'Công nghệ cao – Thẩm mỹ da': ('Dùng laser, ánh sáng, RF và siêu âm: không phù hợp với người đang mang thai, cho con bú, có máy tạo nhịp tim '
                                   'hoặc cấy ghép kim loại vùng điều trị, động kinh, đang dùng isotretinoin hoặc thuốc tăng nhạy cảm ánh sáng, '
                                   'da đang viêm hoặc có vết thương hở. Cần tư vấn và đánh giá da trước khi làm.'),
    'Massage Thụy Điển Cổ Điển': _MASSAGE,
    'Chăm Sóc Da Mụn, Kiểm Soát Bã Nhờn': ('Có dùng công nghệ ánh sáng: người đang mang thai, cho con bú, đang dùng isotretinoin hoặc thuốc tăng nhạy cảm '
                                           'ánh sáng cần tư vấn trước. Mụn viêm nặng, mụn bọc hoặc da có vết thương hở nên gặp bác sĩ da liễu trước.'),
    'Trị Liệu Massage Đá Nóng': _HEAT,
    'Chăm Sóc Vùng Mắt Giảm Quầng Thâm': ('Không thực hiện khi mắt hoặc vùng da quanh mắt đang viêm, kích ứng, vừa phẫu thuật hoặc tiêm thẩm mỹ '
                                          'vùng mắt. Báo trước nếu dị ứng mỹ phẩm hoặc đang đeo kính áp tròng.'),
    'Waxing Lông Toàn Chân bằng Sáp Hữu Cơ': ('Không thực hiện trên da có vết thương hở, viêm, bỏng nắng, giãn tĩnh mạch hoặc khi đang dùng isotretinoin, '
                                              'retinoid. Người đang mang thai có da nhạy cảm hơn nên báo trước; người dị ứng sáp cần thử trước trên vùng nhỏ.'),
    'Tắm Trắng và Dưỡng Ẩm Chuyên Sâu': ('Không thực hiện khi da đang kích ứng, bỏng nắng hoặc có vết thương hở. Người đang mang thai, cho con bú '
                                         'hoặc dị ứng mỹ phẩm cần báo trước để kiểm tra thành phần kem tắm trắng.'),
    'Massage Bầu Thư Giãn và Giảm Phù Nề': ('Dành cho mẹ bầu khi thai kỳ ổn định, thường từ tam cá nguyệt thứ hai. Không thực hiện khi thai kỳ có nguy cơ '
                                            '(ra máu, tiền sản giật, dọa sinh non) nếu chưa có ý kiến bác sĩ; hãy báo tuổi thai và tình trạng sức khỏe cho kỹ thuật viên.'),
    'Liệu Trình Chống Lão Hóa Săn Chắc Da Mặt': _RF,
    'Massage Thái Cổ Truyền Không Dầu': _DEEP_MASSAGE,
    'Đắp Mặt Nạ Vàng 24K Cao Cấp': ('Báo trước nếu dị ứng kim loại hoặc mỹ phẩm; không thực hiện trên da đang viêm hoặc có vết thương hở. '
                                    'Người đang mang thai, cho con bú nên báo để kiểm tra thành phần mặt nạ.'),
    'Chăm Sóc và Phục Hồi Da Đầu, Tóc Hư Tổn': _HAIR,
    'Tẩy Tế Bào Chết Toàn Thân Muối Biển Tinh Dầu': ('Có tinh dầu (oải hương, tràm trà): người dị ứng tinh dầu, đang mang thai hoặc cho con bú cần báo trước. '
                                                     'Không thực hiện trên da có vết thương hở, trầy xước, bỏng nắng hoặc vừa waxing, cạo lông.'),
    'Massage Bấm Huyệt Phản Xạ Lòng Bàn Chân': ('Người đang mang thai cần báo trước vì một số huyệt ở bàn chân và cổ chân cần tránh. Không thực hiện khi '
                                                'bàn chân có vết thương, nhiễm trùng, huyết khối tĩnh mạch hoặc gout đang sưng đau.'),
    'Liệu Trình Trị Thâm Nám Bằng Laser Tái Tạo': _LASER,
    'Massage Trị Liệu Bằng Ống Tre': ('Không phù hợp với người đang mang thai, loãng xương, giãn tĩnh mạch, đang dùng thuốc chống đông hoặc có chấn thương '
                                      'cơ xương khớp. Báo kỹ thuật viên nếu thấy quá nóng hoặc đau.'),
    'Chăm Sóc Chống Lão Hóa Vùng Cổ và Vai': ('Báo trước nếu dị ứng mỹ phẩm, có bệnh tuyến giáp, vừa phẫu thuật vùng cổ hoặc da đang kích ứng. '
                                              'Người đang mang thai, cho con bú nên báo để kiểm tra thành phần sản phẩm.'),
    'Liệu Trình Xông Hơi và Detox Cơ Thể': ('Không phù hợp với người đang mang thai, có bệnh tim mạch, huyết áp cao hoặc thấp, hen suyễn nặng, động kinh, '
                                            'đang sốt hoặc dị ứng thảo dược. Uống đủ nước và báo ngay nếu thấy chóng mặt.'),
    'Trị Liệu Hương Thơm Thư Giãn Sâu': ('Dùng tinh dầu nguyên chất: người đang mang thai, cho con bú, dị ứng tinh dầu, hen suyễn hoặc động kinh cần '
                                         'tư vấn trước để chọn loại tinh dầu phù hợp hoặc đổi sang dịch vụ không dùng tinh dầu.'),
    'Peeling Hóa Học Tái Tạo Bề Mặt Da': _PEEL,
    'Phục Hồi và Làm Dịu Da Sau Khi Đi Nắng': ('Không thực hiện khi da bỏng nắng phồng rộp, chảy dịch hoặc kèm sốt: nên gặp bác sĩ trước. '
                                               'Báo trước nếu dị ứng mỹ phẩm hoặc lô hội.'),
    'Đắp Bột Acrylic Tăng Cường Độ Dài Móng': ('Không thực hiện khi móng hoặc da quanh móng đang viêm, nhiễm nấm. Người dị ứng acrylic, keo, hóa chất làm móng '
                                               'hoặc đang mang thai cần báo trước vì có mùi hóa chất mạnh.'),
    'Gội Đầu Dưỡng Sinh Thảo Dược Truyền Thống': ('Báo trước nếu dị ứng thảo dược như bồ kết, sả, hương nhu hoặc da đầu đang viêm, có vết thương. '
                                                  'Người đang mang thai có thể làm nếu tư thế nằm thoải mái và không dị ứng thảo dược.'),
    'Ủ Tóc Phục Hồi Hư Tổn bằng Keratin': ('Báo trước nếu dị ứng sản phẩm tóc hoặc da đầu đang viêm, có vết thương. Người đang mang thai, cho con bú '
                                           'nên báo để kỹ thuật viên chọn sản phẩm không chứa formaldehyde.'),
    'Massage Giảm Đau Lưng và Vùng Thắt Lưng': ('Không phù hợp với người đang mang thai, thoát vị đĩa đệm cấp, chấn thương hoặc vừa phẫu thuật vùng lưng, '
                                                'loãng xương, đang dùng thuốc chống đông. Đau lưng kéo dài nên khám bác sĩ trước.'),
    'Bấm Huyệt Toàn Thân Giúp Cân Bằng Năng Lượng': ('Không phù hợp với người đang mang thai, loãng xương, đang dùng thuốc chống đông, có bệnh tim mạch '
                                                     'hoặc vừa phẫu thuật. Báo kỹ thuật viên nếu thấy đau.'),
    'Sơn Gel 3D và Vẽ Trang Trí Nổi': ('Không thực hiện khi móng hoặc da quanh móng đang viêm, nhiễm nấm. Báo trước nếu dị ứng sơn gel, keo; '
                                       'gel được làm khô bằng đèn UV/LED nên người dùng thuốc tăng nhạy cảm ánh sáng cần báo trước.'),
    'Massage Bằng Túi Thảo Dược Làm Nóng': _HEAT,
    'Cắt Da Chân Chuyên Sâu và Dưỡng Móng': ('Người tiểu đường, đang dùng thuốc chống đông hoặc có vấn đề tuần hoàn bàn chân cần báo trước. '
                                             'Không thực hiện khi bàn chân có vết thương hở, nhiễm trùng hoặc nấm.'),
    'Hấp Dầu Ozone Tăng Cường Độ Ẩm và Sáng Bóng': _HAIR,
    'Túi thảo dược': _HEAT,
    'Lấy nhân mụn cơ bản': _EXTRACTION,
    'Lấy nhân mụn chuyên sâu': _EXTRACTION,
    'Làm sạch mụn đầu đen vùng mũi': ('Không thực hiện khi vùng mũi đang viêm, có vết thương hở hoặc vừa làm thủ thuật thẩm mỹ vùng mũi. '
                                      'Báo trước nếu dị ứng mỹ phẩm hoặc đang dùng thuốc trị mụn.'),
    'Chăm sóc da mụn đầu trắng': _EXTRACTION,
    'Chăm sóc da nhiều mụn ẩn': _ACNE,
    'Chăm sóc da dầu dễ nổi mụn': _ACNE,
    'Làm sạch và chăm sóc da mụn cám': _ACNE,
    'Chăm sóc da mụn tuổi dậy thì': ('Dịch vụ dịu nhẹ cho da tuổi dậy thì. Mụn viêm nặng, mụn bọc nên gặp bác sĩ da liễu trước; '
                                     'báo trước nếu dị ứng mỹ phẩm hoặc đang dùng thuốc trị mụn.'),
    'Chăm sóc da mụn vùng trán': _ACNE,
    'Chăm sóc da mụn vùng cằm': _ACNE,
    'Chăm sóc da mụn vùng lưng': ('Không thực hiện trên vùng lưng có vết thương hở hoặc mụn viêm nặng. Báo trước nếu dị ứng mỹ phẩm, '
                                  'đang dùng thuốc trị mụn, đang mang thai hoặc cho con bú để chọn sản phẩm phù hợp.'),
    'Làm dịu da sau lấy nhân mụn': _GENTLE,
    'Phục hồi hàng rào bảo vệ da mụn': _GENTLE,
    'Cấp ẩm cho da mụn nhạy cảm': _GENTLE,
    'Chăm sóc da có thâm sau mụn': _GENTLE,
    'Chăm sóc da mụn viêm nhẹ': ('Chỉ dành cho mụn viêm nông, nhẹ. Mụn viêm lan rộng, mụn bọc, mụn mủ nhiều hoặc kèm sốt, đau nên gặp bác sĩ da liễu '
                                 'trước. Báo trước nếu đang dùng thuốc trị mụn, dị ứng mỹ phẩm, đang mang thai hoặc cho con bú.'),
    'Làm sạch da mụn kết hợp mặt nạ làm dịu': _ACNE,
    'Liệu trình chăm sóc da dầu mụn chuyên sâu': _ACNE,
    'Chăm sóc da sau mụn và hỗ trợ đều màu': _GENTLE,
    'Tư vấn chống nắng chuyên biệt cho da nám': ('Buổi tư vấn không xâm lấn, phù hợp với cả người đang mang thai hoặc cho con bú. '
                                                 'Hãy báo nếu bạn dị ứng kem chống nắng hoặc đang dùng thuốc điều trị nám.'),
    'Chăm sóc phục hồi hàng rào da hỗ trợ nám': _GENTLE,
    'Peel Mandelic Acid nhẹ hỗ trợ đều màu da': _PEEL,
    'Peel Glycolic Acid nông theo chỉ định': _PEEL,
    'Chăm sóc dưỡng sáng với Vitamin C và cấp ẩm': ('Báo trước nếu da nhạy cảm hoặc từng kích ứng với vitamin C, đang dùng thuốc điều trị da hoặc '
                                                    'da đang viêm, có vết thương hở. Người đang mang thai, cho con bú nên báo để kiểm tra thành phần.'),
    'Laser Q-Switched cho đốm nâu khu trú 5–10 cm²': _LASER,
    'Laser Picosecond cho đốm nâu 10–15 cm²': _LASER,
    'Laser Picosecond hỗ trợ nám hai má': _LASER,
    'Khám đánh giá và lập phác đồ điều trị sẹo': ('Buổi khám không xâm lấn, phù hợp với mọi khách. Hãy báo bác sĩ nếu đang mang thai, cho con bú, '
                                                  'dùng isotretinoin, thuốc chống đông hoặc có cơ địa sẹo lồi để được lập phác đồ an toàn.'),
    'Vi kim kích thích collagen cho sẹo rỗ nông': _NEEDLE,
    'RF vi kim điều trị sẹo rỗ và sẹo lõm': ('Kết hợp vi kim và sóng RF nên không phù hợp với người đang mang thai, cho con bú, có máy tạo nhịp tim '
                                             'hoặc cấy ghép kim loại vùng điều trị, đang dùng isotretinoin hoặc thuốc chống đông, có rối loạn đông máu, '
                                             'sẹo lồi, mụn viêm hoặc nhiễm trùng da vùng điều trị. Cần bác sĩ khám và lập phác đồ trước khi làm.'),
    'Laser Fractional CO₂ cho sẹo rỗ toàn mặt': _LASER,
    'Laser Fractional Er:YAG tái tạo bề mặt sẹo': _LASER,
    'Laser 1550 nm hỗ trợ cải thiện sẹo lõm': _LASER,
    'Laser Pico giây hỗ trợ sẹo mụn hai má': _LASER,
    'Bóc tách đáy sẹo lượn sóng (Subcision)': _PROCEDURE,
    'Chấm TCA CROSS cho sẹo đáy nhọn': ('Dùng acid TCA nồng độ cao: không phù hợp với người đang mang thai, cho con bú, đang dùng isotretinoin, '
                                        'có cơ địa sẹo lồi, da đang viêm hoặc có vết thương hở. Chỉ thực hiện sau khi bác sĩ khám và chỉ định.'),
    'Xử lý sẹo đáy vuông sâu bằng Punch Excision': _PROCEDURE,
    'Soi da và tư vấn phác đồ kiểm soát nám': ('Buổi soi da và tư vấn không xâm lấn, phù hợp với cả người đang mang thai hoặc cho con bú. '
                                               'Hãy báo nếu bạn đang dùng thuốc điều trị nám hoặc thuốc nội tiết.'),
    'Laser Nd:YAG năng lượng thấp hỗ trợ nám': _LASER,
    'Vi kim hỗ trợ điều trị nám theo chỉ định': _NEEDLE,
    'Tiêm Tranexamic Acid trong da hỗ trợ nám': ('Thủ thuật tiêm: không phù hợp với người đang mang thai, cho con bú, có tiền sử huyết khối, rối loạn đông máu, '
                                                 'đang dùng thuốc chống đông hoặc thuốc tránh thai nội tiết, dị ứng tranexamic acid. '
                                                 'Chỉ thực hiện sau khi bác sĩ khám và chỉ định.'),
}


def _key(name):
    text = unicodedata.normalize('NFD', str(name or '').casefold().replace('đ', 'd'))
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return ' '.join(re.findall(r'[a-z0-9]+', text))


def upgrade():
    op.add_column('dichvu', sa.Column('health_advice', sa.Text(), nullable=True))
    advice = {_key(name): text for name, text in ADVICE.items()}
    bind = op.get_bind()
    rows = bind.execute(sa.text('SELECT madv, tendv FROM dichvu WHERE health_advice IS NULL')).all()
    for madv, tendv in rows:
        bind.execute(sa.text('UPDATE dichvu SET health_advice = :advice WHERE madv = :madv'),
                     dict(advice=advice.get(_key(tendv), GENERAL), madv=madv))


def downgrade():
    op.drop_column('dichvu', 'health_advice')
