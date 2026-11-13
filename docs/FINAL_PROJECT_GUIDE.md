# Inspectra — Final Project Guide

## 1. Project overview

Inspectra evaluates a public GitHub repository using collected, traceable
evidence. A user registers a repository, synchronizes a GitHub snapshot, runs
analysis, optionally validates a written project explanation, and generates a
report. Results always identify the snapshot commit used for the evaluation.

## 2. Implemented features

| Area | Delivered capability |
| --- | --- |
| Authentication | Registration, login, refresh-token sessions, logout, profile and session management. |
| Repository evidence | Public GitHub repository registration, background synchronization, immutable snapshots, and evidence views. |
| Contribution analysis | Commit activity and message quality indicators with findings and recommendations. |
| Code-quality analysis | Repository structure, documentation, test-file, dependency-manifest, and hygiene checks. |
| Security analysis | Sensitive-file, private-key, unsafe configuration, hard-coded-secret-marker, and dependency vulnerability checks. |
| Scoring | Contribution 30%, code quality 40%, security 30%; critical security findings override the risk level. |
| Explanation validation | Advisory comparison of a user's project statements with the saved snapshot evidence. |
| Reports and review | Saved, evidence-bound reports with scores, findings, recommendations, validation results, limitations, browser Print/Save PDF, and HR review decisions. |
| Role workflow | Developers submit reports; HR reviewers approve, reject, or request changes; administrators manage users/roles and monitor system activity. |

## 3. Architecture

```text
Next.js web app (localhost:3000)
        |
        | JSON API + bearer access token
        v
FastAPI API (localhost:8000/api/v1)
        |                    |
        v                    v
PostgreSQL             Redis + Celery worker
  users, repos,          asynchronous GitHub collection
  snapshots, analyses,
  findings, reports
        |
        v
GitHub REST API (public repository evidence)
```

The detailed diagrams are in [SYSTEM_DIAGRAMS.md](SYSTEM_DIAGRAMS.md).

## 4. Local setup and start

### Prerequisites

- Python 3.12 and the server virtual environment
- Node.js and npm
- PostgreSQL
- Redis
- A GitHub personal access token is recommended for higher GitHub API limits

### Configuration

Copy `server/.env.example` to `server/.env`, then set a valid:

```dotenv
DATABASE_URL=postgresql://inspectra_user:password@localhost:5432/inspectra
JWT_SECRET=a_unique_random_secret_at_least_32_characters_long
GITHUB_TOKEN=optional_but_recommended_token
```

Never commit `server/.env`, tokens, or passwords. The frontend default API URL
is `http://localhost:8000/api/v1`.

### Start order

```powershell
# 1. Start PostgreSQL and Redis.

# 2. Apply migrations and start API.
cd E:\Inspectra\server
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload

# 3. Start Celery in a second terminal (Windows-compatible pool).
cd E:\Inspectra\server
.\.venv\Scripts\python.exe -m celery -A tasks.celery_app.celery_app worker --loglevel=INFO --pool=solo

# 4. Start Next.js in a third terminal.
cd E:\Inspectra\client
npm install
npm run dev
```

Open `http://localhost:3000`. Current schema migration head is `20261005_09`.

## 5. User workflow and demo script

1. Register an account and sign in.
2. Add a public GitHub repository from the **Repositories** page.
3. Click **Synchronize** and wait for the repository status to become **Ready**.
4. Inspect the repository evidence and record the displayed commit SHA.
5. Open **Analyses**, select the ready repository, and click **Run analysis**.
6. Review final score, category scores, findings, recommendations, and analysis limitations.
7. Enter a project explanation of at least 20 characters and click **Compare explanation**.
8. Explain that supported/partially-supported/unsupported/cannot-verify labels are advisory evidence labels, not authorship proof.
9. Open **Reports**, select the same repository, and click **Generate report**.
10. Click **Submit for HR review**. Sign in as a reviewer, open `/reviews`, and record an approve, reject, or request-changes decision.
11. Sign in as an administrator, open `/admin`, and demonstrate user-role management, operational metrics, jobs, and audit activity.
12. Confirm the report commit SHA matches the analyzed snapshot, then use **Print / Save PDF**.

Useful frontend pages:

- `/` — repositories and evidence
- `/analyses` — analysis and explanation validation
- `/reports` — generated reports
- `/reviews` — HR review queue
- `/admin` — administrator workspace

## 6. API summary

All application endpoints are prefixed with `/api/v1`. Swagger documentation is
available at `http://localhost:8000/docs` while the API is running.

| Area | Main endpoints |
| --- | --- |
| Auth | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` |
| Repositories | `POST /repositories`, `GET /repositories`, `GET/DELETE /repositories/{id}` |
| Synchronization | `POST /repositories/{id}/sync`, `GET /repositories/{id}/sync-status` |
| Evidence | `GET /repositories/{id}/github` plus commits, contributors, branches, languages, files, and README views |
| Analysis | `POST /analysis/{id}/start`, `GET /analysis/{id}/result`, `GET /analysis/{id}/history` |
| Explanation | `POST /analysis/{id}/explanation`, `GET /analysis/{id}/explanations` |
| Reports | `POST /reports/{id}/generate`, `GET /reports/{id}`, `GET /reports/{id}/history` |
| Review | `POST /reports/{id}/submit`, `GET /reviews/queue`, `GET /reviews/{report_id}`, `POST /reviews/{report_id}/decision` |
| Admin | `GET /admin/overview`, `GET /admin/users`, `PATCH /admin/users/{id}`, `GET /admin/jobs`, `GET /admin/audit-events` |

## 7. Verification checklist

Run the following before demonstration or submission:

```powershell
cd E:\Inspectra\server
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m pytest -q

cd E:\Inspectra\client
npm run build
```

The latest verified result was **43 backend tests passed** and a successful
Next.js production build with `/analyses` and `/reports` pages.

For screenshots, capture:

- Repository evidence view showing status **Ready** and a commit SHA
- Analysis score cards and findings
- Explanation comparison results
- Generated report and browser PDF print dialog

## 8. Known limitations and honest scope

- Only public GitHub repositories are supported.
- GitHub collection can be delayed by GitHub rate limits; a valid `GITHUB_TOKEN`
  is recommended.
- Dependency vulnerability checks only evaluate exact dependency versions;
  ranges such as `^19.0.0`, `>=2.0`, and `latest` are not safely checkable.
- Code-quality checks are repository-evidence indicators, not a replacement for
  a complete language-specific static-analysis suite.
- Explanation comparison is deterministic and advisory; it cannot prove
  authorship, honesty, security, or implementation completeness.
- Reports use browser Print/Save PDF; server-generated PDF export/storage is not implemented.

## 9. Suggested future work

1. Add lock-file parsing for more complete dependency vulnerability results.
2. Add language-specific linters, test coverage import, complexity, and
   duplication analysis.
3. Add report review/approval roles and audit trails.
4. Add server-side PDF generation and report export storage.
5. Add CI/CD, deployment configuration, monitoring, backups, and end-to-end
   browser tests.
