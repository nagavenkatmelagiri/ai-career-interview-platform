import type { ExperienceLevel, InterviewType, Points, PracticeArea, ScoreParts } from "../api/types";

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });
const dateTimeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export const formatDate = (iso: string) => dateFormat.format(new Date(iso));
export const formatDateTime = (iso: string) => dateTimeFormat.format(new Date(iso));

export function formatPoints(points: Points): string {
  return points === null ? "Not assessed" : String(points);
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

export function formatMonths(months: number): string {
  const years = Math.floor(months / 12);
  const rest = months % 12;
  return [years && plural(years, "year"), rest && plural(rest, "month")].filter(Boolean).join(" ") || "0 months";
}

const CATEGORY_NAMES: Record<string, string> = {
  PROGRAMMING_LANGUAGE: "Programming languages",
  FRAMEWORK: "Frameworks",
  DATABASE: "Databases",
  CLOUD_INFRASTRUCTURE: "Cloud and infrastructure",
  DEVOPS_TOOL: "Tools and DevOps",
  DATA_SCIENCE_AI: "Data science and AI",
  TESTING: "Testing",
  ARCHITECTURE: "Architecture and concepts",
  METHODOLOGY: "Methods",
  SOFT_SKILL: "Soft skills",
};

export const categoryName = (category: string) => CATEGORY_NAMES[category] ?? category;

export const PART_NAMES: Record<keyof ScoreParts, string> = {
  technical: "Technical skills",
  experience: "Experience",
  soft: "Soft skills",
};
export const PART_KEYS: (keyof ScoreParts)[] = ["technical", "experience", "soft"];

export const INTERVIEW_TYPES: Record<InterviewType, string> = {
  MIXED: "Mixed",
  TECHNICAL: "Technical",
  BEHAVIORAL: "Behavioural",
};

export const PRACTICE_AREAS: Record<PracticeArea, string> = {
  APTITUDE: "Aptitude",
  DATABASE: "Database",
};

/** The server's message, except for the one that assumes the AI model runs on the same computer as the website. */
export function interviewProblem(error: { code: string; message: string } | null, fallback: string): string {
  if (error?.code === "model_unavailable") {
    return "The AI model did not answer. Please try again. If you run CareerAI yourself, check that Ollama is running.";
  }
  return error?.message ?? fallback;
}

export const EXPERIENCE_LEVELS: Record<ExperienceLevel, string> = {
  INTERN: "Intern",
  JUNIOR: "Junior",
  MID_LEVEL: "Mid level",
  SENIOR: "Senior",
  STAFF_LEAD: "Staff or lead",
};
