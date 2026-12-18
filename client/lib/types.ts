export type User = {
  user_id: string;
  name: string;
  email: string;
  role: string;
  status: string;
  github_username: string | null;
  github_identity_status: string;
  created_at: string;
};

export type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
};

export type Repository = {
  repository_id: string;
  owner_user_id: string;
  repository_url: string;
  repository_name: string;
  owner_name: string;
  github_repository_id: number | null;
  visibility: string;
  default_branch: string | null;
  primary_language: string | null;
  status: string;
  last_synchronized_at: string | null;
  last_error_code: string | null;
  last_error_message: string | null;
  submitted_at: string;
  updated_at: string;
};

export type RepositoryList = {
  items: Repository[];
  pagination: {
    page: number;
    page_size: number;
    total_items: number;
    total_pages: number;
  };
};

export type Job = {
  job_id: string;
  job_type: string;
  status: "queued" | "running" | "completed" | "failed";
  resource_id: string | null;
  progress_percent: number;
  stage: string | null;
  attempt_count: number;
  error_code: string | null;
  error_message: string | null;
  queued_at: string;
  started_at: string | null;
  finished_at: string | null;
};

export type Snapshot = {
  snapshot_id: string;
  repository_id: string;
  commit_sha: string;
  default_branch: string;
  github_repository_id: number;
  collected_at: string;
  collector_version: string;
  metadata: Record<string, unknown>;
  coverage: Record<string, unknown>;
};

export type Evidence = {
  snapshot: Snapshot;
  commits: Record<string, unknown>[];
  contributors: Record<string, unknown>[];
  branches: Record<string, unknown>[];
  languages: Record<string, number>;
  pullRequests: Record<string, unknown>[];
  reviews: Record<string, unknown>[];
  files: Record<string, unknown>[];
  readme: string;
};

export type Finding = {
  finding_id: number;
  category: string | null;
  severity: string | null;
  title: string | null;
  description: string | null;
  recommendation: string | null;
};

export type AnalysisResult = {
  analysis_id: number;
  repository_id: string;
  snapshot_id: string | null;
  commit_sha: string | null;
  contribution_score: number | null;
  code_quality_score: number | null;
  security_score: number | null;
  final_score: number | null;
  risk_level: string | null;
  analyzed_date: string | null;
  findings: Finding[];
  contribution?: { limitations?: string[] };
  code_quality?: { limitations?: string[] };
  security?: { limitations?: string[] };
  scoring?: { critical_security_override?: boolean };
};

export type ExplanationComparison = { comparison_id: number; commit_sha: string | null; results: { statement: string; status: string; evidence: string }[]; limitations: string[]; };

export type AIInsight = {
  summary: string;
  strengths: string[];
  risks: string[];
  next_steps: string[];
  disclaimer: string;
  provider: string;
  model: string;
};

export type ReportContent = {
  evidence: { repository_url: string; repository_name: string; owner_name: string; default_branch: string | null; commit_sha: string | null; collected_at: string | null; };
  scores: { final: number | null; contribution: number | null; code_quality: number | null; security: number | null; risk_level: string | null; };
  findings: Omit<Finding, "finding_id">[];
  recommendations: string[];
  explanation_comparison: { explanation: string; results: { statement: string; status: string; evidence: string }[]; limitations: string[]; } | null;
  limitations: string[];
};

export type ProjectReport = {
  report_id: number;
  repository_id: string;
  report_title: string;
  summary: string;
  snapshot_id: string | null;
  analysis_id: number | null;
  explanation_comparison_id: number | null;
  status: "draft" | "submitted" | "approved" | "rejected" | "changes_requested";
  submitted_at: string | null;
  assigned_reviewer_id: string | null;
  assigned_reviewer: string | null;
  reviewed_at: string | null;
  review_comment: string | null;
  reviewed_by: string | null;
  generated_date: string | null;
  content: ReportContent;
};

export type ReviewerOption = { user_id: string; name: string; email: string; };

export type ReviewReport = Omit<ProjectReport, "repository_id"> & {
  repository_id: string;
  repository_name: string;
  owner_name: string;
  developer_name: string;
};

export type AdminOverview = {
  users: { total: number; developers: number; reviewers: number; administrators: number; inactive: number; };
  repositories: { total: number; ready: number; in_progress: number; failed: number; };
  reports: { total: number; submitted: number; approved: number; changes_requested: number; rejected: number; };
  jobs: { active: number; failed: number; };
};

export type AdminUser = Pick<User, "user_id" | "name" | "email" | "role" | "status" | "created_at">;
export type AdminJob = { job_id: string; job_type: string; status: string; progress_percent: number; stage: string | null; error_code: string | null; created_at: string; repository_id: string | null; };
export type AdminAuditEvent = { id: string; action: string; outcome: string; resource_type: string; resource_id: string | null; actor_name: string | null; created_at: string; };
