/**
 * Words from a person's own resume or answer, marked like a highlighter pen.
 * With `terms`, only the first one found is marked. Without a match the whole quote is marked.
 */
export function Quote({ text, terms = [] }: { text: string; terms?: string[] }) {
  const lower = text.toLowerCase();
  for (const term of terms) {
    const start = term ? lower.indexOf(term.toLowerCase()) : -1;
    // Changing the case can change the length of a few letters, and then the position would be wrong.
    if (start < 0 || lower.length !== text.length) continue;
    const end = start + term.length;
    return <>“{text.slice(0, start)}<mark>{text.slice(start, end)}</mark>{text.slice(end)}”</>;
  }
  return <>“<mark>{text}</mark>”</>;
}
