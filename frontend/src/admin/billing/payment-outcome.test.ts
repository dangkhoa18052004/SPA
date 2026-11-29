import { describe, it, expect } from 'vitest';
import { paymentOutcome } from './payment-outcome';
describe('payment reconciliation after a lost response', () => {
  it('never reports unpaid when reconciliation fails', async () => {
    expect((await paymentOutcome(async () => { throw new Error('offline'); })).state).toBe('unknown');
  });
  it('reports only a successfully read server state', async () => {
    for (const [trangthai, state] of [['Đã thanh toán', 'paid'], ['Chưa thanh toán', 'unpaid']])
      expect((await paymentOutcome(async () => ({ trangthai }))).state).toBe(state);
  });
});
