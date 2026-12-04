import {describe,it,expect} from 'vitest';
import {invoiceAmounts,appointmentTime,vietnameseDay} from './presentation';
describe('customer financial wording',()=>{
  it('a paid invoice keeps its total but owes zero',()=>{
    expect(invoiceAmounts({trangthai:'Đã thanh toán',tongtien:'300000',payable_amount:'200000'})).toEqual({total:200000,paid:200000,due:0});
  });
  it('unpaid and cancelled invoices never report money already received',()=>{
    expect(invoiceAmounts({trangthai:'Chưa thanh toán',tongtien:'300000'})).toEqual({total:300000,paid:0,due:300000});
    expect(invoiceAmounts({trangthai:'Đã hủy',tongtien:'300000'})).toEqual({total:300000,paid:0,due:0});
  });
});
describe('unambiguous appointment dates',()=>{
  it('spells out day and month instead of relying on the native date format',()=>{
    expect(vietnameseDay('2026-12-03')).toBe('Ngày 03 tháng 12 năm 2026');
  });
  it('shows minute precision in spa time, including device-independent UTC conversion',()=>{
    expect(appointmentTime('2026-12-03T02:00:59Z')).toBe('09:00 · Ngày 03 tháng 12 năm 2026');
    expect(appointmentTime('2026-12-03T09:00:59')).toBe('09:00 · Ngày 03 tháng 12 năm 2026');
  });
});
