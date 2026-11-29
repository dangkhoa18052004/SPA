import { expect, it } from 'vitest';
import { appointmentStatus, appointmentStatusColors, appointmentStatusLabels } from './appointment-status';

it('offers four booking statuses with no separate confirmation queue', () => {
  expect(Object.keys(appointmentStatusLabels)).toEqual(['confirmed', 'in_progress', 'completed', 'cancelled']);
  expect(appointmentStatusLabels).not.toHaveProperty('pending');
  expect(appointmentStatusColors).not.toHaveProperty('pending');
});

it('includes legacy appointments in the confirmed view while preserving other states', () => {
  const rows = ['pending', 'confirmed', 'in_progress', 'cancelled'];
  expect(rows.filter(status => appointmentStatus(status) === 'confirmed')).toEqual(['pending', 'confirmed']);
  expect(appointmentStatusLabels[appointmentStatus('pending')]).toBe('Đã xác nhận');
  expect(appointmentStatus('in_progress')).toBe('in_progress');
});
