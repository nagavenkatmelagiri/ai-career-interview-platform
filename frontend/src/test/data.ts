// Invented records for tests.
import type { Interview, InterviewQuestion, Job, JobDetail, MatchListItem, MatchReport, Resume, ResumeDetail, ScorePart } from "../api/types";

export const resume: Resume = {
  id: "r1", status: "COMPLETED", error: null, ready_to_match: true, file_name: "asha.pdf",
  mime_type: "application/pdf", file_size_bytes: 54_283, created_at: "2026-01-02T10:00:00Z",
};

export const resumeDetail: ResumeDetail = {
  ...resume,
  skills: [{ skill: "Python", category: "PROGRAMMING_LANGUAGE", source: "Built kites with Python" }],
  parsed_data: {
    contact: {
      name: "Asha Rao", email: "asha@example.com", phone: null, linkedin: "https://linkedin.com/in/asha-example",
      github: "github.com/asha-example", other_links: ["javascript:alert(1)"],
    },
    summary: "<img src=x onerror=alert(1)> Kite engineer",
    experience: [], total_experience_months: 0, education: [], certifications: [], achievements: [], languages: [],
    // Without the newer fields, as in a resume that was parsed long ago.
    projects: [{ name: "Kite Shop", description: ["Sold kites"] }],
    warnings: ["experience_section_not_found"],
  },
};

export const job: Job = {
  id: "j1", status: "COMPLETED", error: null, ready_to_match: true, title: "Kite Developer", company: "Kite Co",
  location: null, created_at: "2026-01-02T10:00:00Z", is_shared: true, is_open: true,
};

export const jobDetail: JobDetail = {
  ...job, text: "Line one\nLine two", minimum_years: 3,
  requirements: [
    { name: "React or Angular", options: ["React", "Angular"], is_required: true, assumed_required: true, source: "React/Angular" },
    { name: "Docker", options: ["Docker"], is_required: false, assumed_required: false, source: "Docker is a plus" },
  ],
};

const part = (points: number | null, maximum: number | null, explanation = "Explained."): ScorePart => ({
  points, maximum, explanation,
});
const gap = (skill: string, is_required: boolean) => ({
  skill, options: skill.split(" or "), category: "FRAMEWORK", is_required, assumed_required: false,
  job_source: `Needs ${skill}`, years: null,
});

export const report: MatchReport = {
  analysis_id: "m1", resume_id: "r1", job_id: "j1", compared_at: "2026-01-03T10:00:00Z", overall_score: 72.67,
  parts: { technical: part(72.67, 100), experience: part(null, null, "Not assessed: no minimum."), soft: part(null, null) },
  matched_skills: [{ ...gap("PostgreSQL or MySQL", true), met_by: ["MySQL"], resume_source: "Used MySQL daily" }],
  related_skills: [{ ...gap("Flask", true), related_skills_held: [{ skill: "Django", similarity: 0.5 }] }],
  missing_skills: [gap("Docker", false), gap("React", true)],
  priorities: [
    { skill: "React", is_required: true, related_skills_held: [] },
    { skill: "Flask", is_required: true, related_skills_held: ["Django"] },
    { skill: "Docker", is_required: false, related_skills_held: [] },
  ],
  text_similarity: { value: 0.5, note: "It does not affect the score." },
  notes: ["The score covers the other parts only."],
};

export function match(id: string, values: Partial<MatchListItem> = {}): MatchListItem {
  return {
    analysis_id: id, resume_id: "r1", resume_name: "asha.pdf", job_id: `job-${id}`, job_title: `Job ${id}`,
    company: null, compared_at: "2026-01-03T10:00:00Z", overall_score: 50, parts: report.parts, gaps: [], ...values,
  };
}

export const listGap = (options: string[], is_required: boolean, related_skills_held: string[] = []) => ({
  skill: options.join(" or "), options, category: "FRAMEWORK", is_required, related_skills_held,
});

export function question(values: Partial<InterviewQuestion> = {}): InterviewQuestion {
  return {
    number: 1, kind: "technical", topic: "Python", question: "What is a tuple?", status: "OPEN", error: null,
    answer: null, points: null, star: null, tips: null, ...values,
  };
}

export function interview(values: Partial<Interview> = {}): Interview {
  return {
    id: "i1", status: "IN_PROGRESS", error: null, interview_type: "MIXED", difficulty: "JUNIOR", resume_id: "r1",
    resume_name: "asha.pdf", job_id: "j1", job_title: "Kite Developer", company: "Kite Co", question_count: 2,
    answered_count: 0, technical_score: null, created_at: "2026-01-04T10:00:00Z", completed_at: null,
    questions: [question()], report: null, ...values,
  };
}
