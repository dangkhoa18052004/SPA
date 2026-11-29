import { expect, it, vi } from 'vitest';
import { isChunkLoadError, recoverChunkLoadError } from './chunk-recovery';

function environment() {
  const values = new Map<string, string>();
  return { values, sessionStorage: { getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => { values.set(key, value); } },
    navigator: { onLine: true }, location: { reload: vi.fn() } };
}

it.each([
  'Failed to fetch dynamically imported module: /static/portal/chunks/Packages-old.js',
  'Unable to preload CSS for /static/portal/assets/booking-old.css',
  'Importing a module script failed.',
  'error loading dynamically imported module: https://spa.test/chunk.js',
  'Loading chunk 12 failed.',
])('recognizes a page asset failure: %s', message => {
  expect(isChunkLoadError(new Error(message))).toBe(true);
});

it('automatically refreshes a failed lazy page once, even if several files fail together', () => {
  const env = environment();
  expect(recoverChunkLoadError(new TypeError('Failed to fetch dynamically imported module'), env, 100_000)).toBe(true);
  expect(recoverChunkLoadError(new Error('Unable to preload CSS'), env, 100_001)).toBe(false);
  expect(env.location.reload).toHaveBeenCalledTimes(1);
});

it('keeps the guard across documents and permits a later independent recovery', () => {
  const env = environment();
  recoverChunkLoadError('Unable to preload CSS', env, 100_000);
  const nextDocument = { ...env, location: { reload: vi.fn() } };
  expect(recoverChunkLoadError('Unable to preload CSS', nextDocument, 130_000)).toBe(false);
  expect(recoverChunkLoadError('Unable to preload CSS', nextDocument, 161_000)).toBe(true);
  expect(nextDocument.location.reload).toHaveBeenCalledTimes(1);
});

it.each([new Error('Request failed'), new TypeError("Cannot read properties of undefined (reading 'items')"), null])(
  'does not hide rendering or API errors: %s', error => {
    const env = environment();
    expect(recoverChunkLoadError(error, env)).toBe(false);
    expect(env.location.reload).not.toHaveBeenCalled();
  });

it('does not refresh while offline or when storage cannot prevent a loop', () => {
  const env = environment();
  env.navigator.onLine = false;
  expect(recoverChunkLoadError('Unable to preload CSS', env)).toBe(false);
  env.navigator.onLine = true;
  env.sessionStorage.setItem = () => { throw new Error('Storage unavailable'); };
  expect(recoverChunkLoadError('Unable to preload CSS', env)).toBe(false);
  expect(env.location.reload).not.toHaveBeenCalled();
});

it('leaves automatic recovery off while a dialog may contain unfinished work', () => {
  const env = { ...environment(), document: { querySelectorAll: () => [{
    getBoundingClientRect: () => ({ width: 320, height: 500 } as DOMRect), closest: () => null,
  }] } };
  expect(recoverChunkLoadError('Unable to preload CSS', env)).toBe(false);
  expect(env.location.reload).not.toHaveBeenCalled();
});
