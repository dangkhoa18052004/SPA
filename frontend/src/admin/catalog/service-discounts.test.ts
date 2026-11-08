import {describe, expect, it} from 'vitest';
import {afterDays, toApiRules, toFormRules} from './ServiceDiscounts';

describe('scheduled service promotions', () => {
  it('adds ten days in Vietnam wall time regardless of browser timezone', () => {
    expect(afterDays('2026-11-08T13:00',10)).toBe('2026-11-18T13:00');
    expect(afterDays('2026-12-28T23:30',10)).toBe('2027-01-07T23:30');
  });
  it('preserves exact selected tiers when editing an existing rule', () => {
    const form = toFormRules([{percent:'10',starts_at:'2026-11-08T13:00:00+07:00',ends_at:'2026-11-18T13:00:00+07:00',tier_codes:['gold']}]);
    expect(form[0].audience).toBe('tiers');
    expect(toApiRules(form)[0].tier_codes).toEqual(['gold']);
    expect(toApiRules(form)[0].starts_at).toBe('2026-11-08T13:00');
  });
  it('never makes a missing tier selection public', () => {
    expect(toApiRules([{percent:10,starts_at:'a',ends_at:'b',audience:'tiers',tier_codes:null}])[0].tier_codes).toEqual([]);
    expect(toApiRules([{percent:10,starts_at:'a',ends_at:'b',audience:'all',tier_codes:['gold']}])[0].tier_codes).toBeNull();
  });
});
