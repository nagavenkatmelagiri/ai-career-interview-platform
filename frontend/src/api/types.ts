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
  email_confirmed: boolean; // Needed before applying for a job.
  is_admin: boolean; // Only decides which menu is shown. The server checks every request itself.
}

/** Shared by resumes and jobs: both are processed in the background. */
export interface Processing {
  id: string;
  status: ProcessingStatus;
  error: { code: string; message: string } | null;
  ready_to_match: boolean;
  can_retry?: boolean; // Resumes only.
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
  is_shared: boolean; // False for a job that only this person can see.
  is_open: boolean;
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

export type JobChanges = Partial<NewJob & { is_open: boolean }>;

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

export type ApplicationStatus = "APPLIED" | "SHORTLISTED" | "REJECTED";

export interface Application {
  id: string;
  status: ApplicationStatus;
  resume_id: string;
  resume_name: string;
  job_id: string;
  job_title: string;
  company: string | null;
  created_at: string;
}

/** What administrators see. */
export interface Applicant extends Application {
  name: string;
  email: string;
  match_score: Points;
  interview_score: Points;
  interview_completed_at: string | null; // Set without a score when nothing in the interview was scored.
}

export interface ApplicantDetail extends Applicant {
  resume: Pick<ResumeDetail, "file_name" | "parsed_data" | "skills">;
  matched_skills: string[];
  missing_required: string[];
}

export interface SuggestedJob {
  job_id: string;
  title: string;
  company: string | null;
  location: string | null;
  overall_score: number;
  experience: string;
  matched_skills: string[];
  missing_required: string[];
}

export interface SuggestedJobs {
  open_jobs: number;
  suitable_jobs: number;
  results: SuggestedJob[];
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

export type InterviewType = "TECHNICAL" | "BEHAVIORAL" | "MIXED";
export type InterviewStatus = "PREPARING" | "FAILED" | "IN_PROGRESS" | "COMPLETED";
export type QuestionStatus = "OPEN" | "CHECKING" | "CHECKED" | "FAILED" | "NOT_ANSWERED";

export interface NewInterview {
  resume_id: string;
  job_id: string;
  interview_type: InterviewType;
  question_count: number;
}

export interface InterviewListItem {
  id: string;
  status: InterviewStatus;
  error: { code: string; message: string } | null;
  interview_type: InterviewType;
  difficulty: ExperienceLevel;
  resume_id: string;
  resume_name: string;
  job_id: string;
  job_title: string;
  company: string | null;
  question_count: number;
  answered_count: number;
  technical_score: Points; // null means "not scored"
  created_at: string;
  completed_at: string | null;
}

export interface PointResult {
  point: string;
  covered: boolean;
  quote: string | null;
}

export interface StarPart {
  part: "situation" | "task" | "action" | "result";
  quote: string | null;
}

export interface InterviewQuestion {
  number: number;
  kind: "technical" | "behavioural";
  topic: string;
  question: string;
  status: QuestionStatus;
  error: { code: string; message: string } | null;
  answer: string | null;
  // These stay null until the answer is checked.
  points: PointResult[] | null;
  star: StarPart[] | null;
  tips: string[] | null;
}

export interface InterviewReport {
  is_final: boolean;
  technical_score: Points;
  calculation: string | null;
  notes: string[];
  strong_areas: string[];
  weak_areas: string[];
  missed_points: { topic: string; points: string[] }[];
  skill_gaps: { skill: string; is_required: boolean }[];
}

export interface Interview extends InterviewListItem {
  questions: InterviewQuestion[];
  report: InterviewReport | null;
}

export type PracticeArea = "APTITUDE" | "DATABASE";

export interface PracticeTestListItem {
  id: string;
  area: PracticeArea;
  question_count: number;
  score: number | null; // null until the test is submitted
  created_at: string;
  submitted_at: string | null;
}

export interface TestQuestion {
  number: number;
  topic: string;
  text: string;
  options: string[];
  chosen: number | null;
  correct: number | null; // The solution is null until the test is submitted.
  explanation: string | null;
}

export interface PracticeTest extends PracticeTestListItem {
  questions: TestQuestion[];
}

export interface NewQuestion {
  area: PracticeArea;
  topic: string;
  text: string;
  options: string[];
  correct: number;
  explanation: string;
}

/** An interview question that an administrator wrote for a job. */
export interface NewJobQuestion {
  kind: "TECHNICAL" | "BEHAVIORAL";
  topic: string;
  text: string;
  points: string[]; // Empty for a behavioural question.
}

export interface JobQuestion extends NewJobQuestion {
  id: string;
  created_at: string;
}

/** What an administrator sees. */
export interface PracticeQuestion extends NewQuestion {
  id: string;
  is_active: boolean;
  created_at: string;
}
