import { describe, expect, it } from 'vitest';
import { translator } from './language-core';

describe('customer translation', () => {
  const t = translator({'Dịch vụ':'Services','Gói dịch vụ':'Service packages','buổi':'sessions','Đã thanh toán':'Paid','Ngày':'Day','tháng':'month','năm':'year'});
  it('translates whole phrases ahead of their fragments', () => {
    expect(t('Gói dịch vụ')).toBe('Service packages');
    expect(t('  Đã thanh toán  ')).toBe('  Paid  ');
  });
  it('handles numeric data, Unicode boundaries and uppercase headings', () => {
    expect(t('10 buổi · 1.500.000 ₫')).toBe('10 sessions · 1.500.000 ₫');
    expect(t('DỊCH VỤ')).toBe('SERVICES');
    expect(t('Ngày 04 tháng 12 năm 2026')).toBe('04 Dec 2026');
  });
  it('preserves identifiers and original Vietnamese', () => {
    expect(t('dang.khoa@example.com · #115 · Đặng Văn Khoa')).toBe('dang.khoa@example.com · #115 · Đặng Văn Khoa');
    expect(t('  Dịch vụ  ', 'vi')).toBe('  Dịch vụ  ');
    expect(t('dịch vụabc')).toBe('dịch vụabc');
  });
  it('matches normalized spacing and literal punctuation safely', () => {
    const translate = translator({'Dịch vụ (VIP)':'Service (VIP)','Mở\n chi tiết':'Open details'});
    expect(translate('Dịch vụ (VIP)')).toBe('Service (VIP)');
    expect(translate('Mở   chi tiết')).toBe('Open details');
  });
  it('keeps a complete database service name inside a dynamic booking label', () => {
    const translate = translator({'Đặt lịch':'Book','Đặt lịch chăm sóc':'Book care','Chăm sóc da mặt cơ bản':'Basic facial care'});
    expect(translate('Đặt lịch Chăm sóc da mặt cơ bản')).toBe('Book Basic facial care');
  });
});
