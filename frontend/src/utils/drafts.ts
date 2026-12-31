// Answers of interviews and practice tests that are not sent yet. They survive a reload and an expired login, but not logging out.
const PREFIX = "answer-draft:";

const keyOf = (ownerId: string, number: number) => `${PREFIX}${ownerId}:${number}`;

export function readDraft(ownerId: string, number: number): string {
  return sessionStorage.getItem(keyOf(ownerId, number)) ?? "";
}

export function saveDraft(ownerId: string, number: number, text: string): void {
  if (text) sessionStorage.setItem(keyOf(ownerId, number), text);
  else sessionStorage.removeItem(keyOf(ownerId, number));
}

/** Without an interview or test, clears all of them. */
export function clearDrafts(ownerId?: string): void {
  const prefix = ownerId ? `${PREFIX}${ownerId}:` : PREFIX;
  for (const key of Object.keys(sessionStorage)) {
    if (key.startsWith(prefix)) sessionStorage.removeItem(key);
  }
}
