export interface Job {
  id: number;
  title: string;
  department: string;
  location: string;
  experience_level: string;
  required_skills: string[];
  description: string;
  status: string;
  is_synthetic: boolean;
}

export interface Candidate {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  location: string;
  years_experience: number;
  skills: string[];
  job_id: number | null;
  interview_status: string;
  notes: string;
  is_synthetic: boolean;
}

export interface Interviewer {
  id: number;
  full_name: string;
  email: string;
  role_title: string;
  specialisations: string[];
  eligible_rounds: string[];
  working_hours: { timezone?: string; start?: string; end?: string };
  availability_slots: { id: number; start_time: string; end_time: string; note: string }[];
}

export interface Interview {
  id: number;
  candidate_id: number;
  interviewer_id: number | null;
  job_id: number | null;
  round_name: string;
  scheduled_start: string | null;
  scheduled_end: string | null;
  duration_minutes: number;
  status: string;
  meeting_link: string;
  integrity_mode_enabled: boolean;
  copilot_notes: string;
  covered_questions: string[];
  candidate_name?: string;
  interviewer_name?: string;
  job_title?: string;
  is_synthetic: boolean;
}

export interface InterviewGuide {
  id: number;
  interview_id: number | null;
  candidate_id: number;
  candidate_name: string;
  job_id: number;
  job_title: string;
  duration_minutes: number;
  agenda: { section: string; minutes: number }[];
  technical_questions: { id: string; topic: string; question: string }[];
  practical_scenarios: { id: string; topic: string; scenario: string }[];
  behavioural_questions: { id: string; topic: string; question: string }[];
  follow_up_questions: string[];
  expected_answer_indicators: string[];
  sources: { id?: string; title: string; source: string; highlights?: string[] }[];
  interviewer_notes: string;
  research_trace: Record<string, unknown>;
}
