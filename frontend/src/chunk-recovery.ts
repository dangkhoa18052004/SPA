const RELOAD_KEY = 'binspa:chunk-reload-at';
const RELOAD_INTERVAL = 60_000;
type RecoveryEnvironment = {
  sessionStorage: Pick<Storage, 'getItem' | 'setItem'>;
  navigator: Pick<Navigator, 'onLine'>;
  location: Pick<Location, 'reload'>;
  document?: { querySelectorAll: (selector: string) => ArrayLike<Pick<Element, 'getBoundingClientRect' | 'closest'>> };
};

export function isChunkLoadError(error: unknown): boolean {
  const message = typeof error === 'string' ? error
    : error && typeof error === 'object' && 'message' in error ? String(error.message) : '';
  return /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|Unable to preload CSS|Loading (?:CSS )?chunk .+ failed/i.test(message);
}

/** A fresh document resolves the current build's hashed files; never retry mutations or loop offline. */
export function recoverChunkLoadError(error: unknown, environment: RecoveryEnvironment = window, now = Date.now()): boolean {
  if (!isChunkLoadError(error) || environment.navigator.onLine === false) return false;
  const dialogs = environment.document?.querySelectorAll('[role="dialog"], dialog[open]');
  if (dialogs && Array.from(dialogs).some(element => {
    const rect = element.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0 && !element.closest('[hidden], [aria-hidden="true"]');
  })) return false;
  try {
    const previous = environment.sessionStorage.getItem(RELOAD_KEY);
    if (previous !== null && Number.isFinite(Number(previous)) && now - Number(previous) < RELOAD_INTERVAL) return false;
    environment.sessionStorage.setItem(RELOAD_KEY, String(now));
    environment.location.reload();
    return true;
  } catch {
    // Without a persistent guard, automatic reloads could loop. Leave the existing manual retry available.
    return false;
  }
}

let installed = false;
export function installChunkRecovery() {
  if (installed) return;
  installed = true;
  window.addEventListener('vite:preloadError', event => {
    if (recoverChunkLoadError((event as Event & { payload: unknown }).payload)) event.preventDefault();
  });
}
