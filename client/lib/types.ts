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
