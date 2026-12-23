// The same rules as the backend, so most mistakes are shown before sending.
// The backend checks everything again and its answer is the one that counts.

export const MAX_FILE_BYTES = 5 * 1024 * 1024;
export const MAX_JOB_CHARS = 20_000;
export const MIN_JOB_LETTERS = 50;
export const MAX_ANSWER_CHARS = 3_000;

type Problem = string | undefined;

export function checkEmail(email: string): Problem {
  const value = email.trim();
  if (!value) return "Enter your email address.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) return "Enter a valid email address.";
  if (value.length > 150) return "The email address is too long.";
}

export function checkNewPassword(password: string): Problem {
  if (password.length < 8) return "Use at least 8 characters.";
  if (password.length > 128) return "Use at most 128 characters.";
  if (/^\d+$/.test(password)) return "Use more than just numbers.";
}

export function checkLength(value: string, maximum: number): Problem {
  if (value.trim().length > maximum) return `Use at most ${maximum} characters.`;
}

export function checkRequired(value: string, message: string): Problem {
  if (!value.trim()) return message;
}

export function checkResumeFile(file: File): Problem {
  if (!/\.(pdf|docx)$/i.test(file.name)) return "Choose a PDF or DOCX file.";
  if (file.size === 0) return "This file is empty.";
  if (file.size > MAX_FILE_BYTES) return "This file is larger than 5 MB.";
}

export function checkJobText(text: string): Problem {
  if (text.length > MAX_JOB_CHARS) return `Use at most ${MAX_JOB_CHARS.toLocaleString("en")} characters.`;
  const letters = text.match(/\p{L}/gu)?.length ?? 0;
  if (letters < MIN_JOB_LETTERS) return "Paste the full job description. This is too short to analyze.";
}

export function checkAnswer(answer: string): Problem {
  if (!/[\p{L}\p{N}]/u.test(answer)) return "Write an answer first.";
  if (answer.length > MAX_ANSWER_CHARS) return `Use at most ${MAX_ANSWER_CHARS.toLocaleString("en")} characters.`;
}

/** Keep only the fields that have a problem: {email: undefined} becomes {}. */
export function collectErrors(checks: Record<string, Problem>): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const [field, problem] of Object.entries(checks)) {
    if (problem) errors[field] = problem;
  }
  return errors;
}
