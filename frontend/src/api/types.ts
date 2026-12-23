// The shapes of the data the API sends. They mirror docs/api.md.

export type ProcessingStatus = "PENDING" | "PROCESSING" | "COMPLETED" | "FAILED";

/** One page of a list. `T` is the type of each item, for example Page<Job>. */
export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Tokens {
  access: string;
  refresh: string;
}

export type ExperienceLevel = "INTERN" | "JUNIOR" | "MID_LEVEL" | "SENIOR" | "STAFF_LEAD";

export interface Profile {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  target_title: string | null;
  experience_level: ExperienceLevel;
  date_joined: string;
}

/** Shared by resumes and jobs: both are processed in the background. */
export interface Processing {
  id: string;
  status: ProcessingStatus;
  error: { code: string; message: string } | null;
  ready_to_match: boolean;
}

export interface Resume extends Processing {
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  created_at: string;
}

export interface ResumeSkill {
  skill: string;
  category: string;
  source: string | null;
}

export interface Experience {
  title: string | null;
  organization: string | null;
  heading: string;
  start: string | null;
  end: string | null;
  is_current: boolean;
  months: number;
  description: string[];
}

export interface Education {
  degree: string | null;
  institution: string | null;
  start: string | null;
  end: string | null;
  grade: string | null;
  text: string[];
}

export interface Project {
  name: string;
  description: string[];
  // Resumes parsed before these fields existed do not have them.
  status?: string | null;
  links?: string[];
  link_labels?: string[];
  technologies?: string[];
}

export interface ParsedResume {
  contact: {
    name: string | null;
    email: string | null;
    phone: string | null;
    linkedin: string | null;
    github: string | null;
    other_links: string[];
  };
  summary: string | null;
  experience: Experience[];
  total_experience_months: number;
  education: Education[];
  projects: Project[];
  certifications: string[];
  achievements: string[];
  languages: string[];
  coursework?: string[];
  coding_practice?: string[];
  warnings: string[];
}

export interface ResumeDetail extends Resume {
  parsed_data: ParsedResume | null;
  skills: ResumeSkill[];
}

export interface Job extends Processing {
  title: string;
  company: string | null;
  location: string | null;
  created_at: string;
}

export interface Requirement {
  name: string;
  options: string[];
  is_required: boolean;
  assumed_required: boolean;
  source: string | null;
}

export interface JobDetail extends Job {
  text: string;
  minimum_years: number | null;
  requirements: Requirement[];
}

export interface NewJob {
  title: string;
  text: string;
  company: string;
  location: string;
}

/** null means "not assessed", which is different from a score of zero. */
export type Points = number | null;

export interface ScorePart {
  points: Points;
  maximum: Points;
  explanation: string;
}

export interface ScoreParts {
  technical: ScorePart;
  experience: ScorePart;
  soft: ScorePart;
}

export interface Gap {
  skill: string;
  options: string[];
  category: string;
  is_required: boolean;
  assumed_required: boolean;
  job_source: string | null;
  years: string | null;
}

export interface MatchedSkill extends Gap {
  met_by: string[];
  resume_source: string | null;
}

export interface RelatedGap extends Gap {
  related_skills_held: { skill: string; similarity: number }[];
}

export interface MatchReport {
  analysis_id: string;
  resume_id: string;
  job_id: string;
  compared_at: string;
  overall_score: Points;
  parts: ScoreParts;
  matched_skills: MatchedSkill[];
  related_skills: RelatedGap[];
  missing_skills: Gap[];
  priorities: { skill: string; is_required: boolean; related_skills_held: string[] }[];
  text_similarity: { value: number | null; note: string };
  notes: string[];
}

export interface MatchListGap {
  skill: string;
  options: string[];
  category: string;
  is_required: boolean;
  related_skills_held: string[];
}

export interface MatchListItem {
  analysis_id: string;
  resume_id: string;
  resume_name: string;
  job_id: string;
  job_title: string;
  company: string | null;
  compared_at: string;
  overall_score: Points;
  parts: ScoreParts;
  gaps: MatchListGap[];
}
