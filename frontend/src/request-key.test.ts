import { afterEach, expect, it, vi } from 'vitest';
import { requestKey } from './request-key';

afterEach(() => vi.unstubAllGlobals());

it('uses the native key when supported', () => {
  vi.stubGlobal('crypto', { randomUUID: () => 'native-operation-key' });
  expect(requestKey()).toBe('native-operation-key');
});

it('creates distinct valid UUIDs without randomUUID on HTTP pages', () => {
  const crypto = globalThis.crypto;
  vi.stubGlobal('crypto', { getRandomValues: crypto.getRandomValues.bind(crypto) });
  const keys = Array.from({ length: 100 }, requestKey);
  expect(new Set(keys).size).toBe(100);
  for (const key of keys) expect(key).toMatch(/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/);
});
