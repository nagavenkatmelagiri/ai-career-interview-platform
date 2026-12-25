// Answers that are not sent yet. They survive a reload and an expired login, but not logging out.
const PREFIX = "answer-draft:";

const keyOf = (interviewId: string, number: number) => `${PREFIX}${interviewId}:${number}`;

export function readDraft(interviewId: string, number: number): string {
  return sessionStorage.getItem(keyOf(interviewId, number)) ?? "";
}

export function saveDraft(interviewId: string, number: number, text: string): void {
  if (text) sessionStorage.setItem(keyOf(interviewId, number), text);
  else sessionStorage.removeItem(keyOf(interviewId, number));
}

/** Without an interview, clears all of them. */
export function clearDrafts(interviewId?: string): void {
  const prefix = interviewId ? `${PREFIX}${interviewId}:` : PREFIX;
  for (const key of Object.keys(sessionStorage)) {
    if (key.startsWith(prefix)) sessionStorage.removeItem(key);
  }
}
