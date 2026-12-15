// The deletion token is shown once by the API. We keep it in this browser only,
// so the person who ran the check can delete it later.
const key = (id: string) => `hiresafe:deletion-token:${id}`;

export function saveToken(id: string, token: string): void {
  try {
    window.localStorage.setItem(key(id), token);
  } catch {
    // Storage can be disabled; deleting will then not be possible from this browser.
  }
}

export function loadToken(id: string): string | null {
  try {
    return window.localStorage.getItem(key(id));
  } catch {
    return null;
  }
}

export function forgetToken(id: string): void {
  try {
    window.localStorage.removeItem(key(id));
  } catch {
    // Nothing to do.
  }
}
