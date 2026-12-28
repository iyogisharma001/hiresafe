// Remembers that the student accepted the first-use notice. Uses the extension page's own
// localStorage, so no "storage" permission is needed. No offer text is ever stored.
// Change the number if the notice changes in a way people should see again.
export const NOTICE_KEY = "hiresafe:notice-accepted";
const VERSION = "1";

export function hasAcceptedNotice(): boolean {
  try {
    return window.localStorage.getItem(NOTICE_KEY) === VERSION;
  } catch {
    // Can't be read: show the notice again.
    return false;
  }
}

export function rememberNoticeAccepted(): void {
  try {
    window.localStorage.setItem(NOTICE_KEY, VERSION);
  } catch {
    // Can't be saved: this check still goes ahead, and the notice comes back next time.
  }
}
