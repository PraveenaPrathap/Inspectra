import { useCallback, useEffect, useMemo, useState } from "react";
import { AdminShell } from "@/components/AdminShell";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import { adminLabel } from "@/lib/admin";
import type { AdminJob } from "@/lib/types";
type JobFilter = "all" | "queued" | "running" | "completed" | "failed";
export default function AdminJobsPage() {
  const { accessToken } = useAuth(); const [jobs, setJobs] = useState<AdminJob[]>([]); const [filter, setFilter] = useState<JobFilter>("all"); const [message, setMessage] = useState("");
  const load = useCallback(async () => { if (!accessToken) return; setJobs((await apiRequest<{ items: AdminJob[] }>("/admin/jobs", {}, accessToken)).items); }, [accessToken]);
  useEffect(() => { void load().catch((error) => setMessage(error instanceof Error ? error.message : "Background jobs could not be loaded")); }, [load]);
  const visible = useMemo(() => jobs.filter((job) => filter === "all" || job.status === filter), [filter, jobs]);
  return <AdminShell active="jobs" title="Background jobs"><section className="admin-page"><header className="admin-hero"><div><p className="eyebrow">Operations</p><h1>Background jobs</h1><p>Track repository synchronization and analysis processing. Failed jobs normally indicate GitHub access, Redis/Celery, or network issues.</p></div></header>{message && <div className="alert error">{message}</div>}<section className="admin-panel"><div className="admin-panel-header"><div><span className="admin-section-kicker">Queue monitor</span><h2>Repository sync and analysis jobs</h2><p>Queued and running jobs are still being processed. Check the error code for failures.</p></div><div className="admin-user-tools"><div role="tablist">{(["all", "queued", "running", "completed", "failed"] as const).map((value) => <button type="button" key={value} className={filter === value ? "active" : ""} onClick={() => setFilter(value)}>{adminLabel(value)}</button>)}</div></div></div>{visible.length ? <div className="admin-job-list">{visible.map((job) => <article key={job.job_id}><span className={`job-dot ${job.status}`} /><div><b>{adminLabel(job.job_type)}</b><small>{job.stage || "Queued"} · {job.progress_percent}% complete · {new Date(job.created_at).toLocaleString()}</small>{job.error_code && <small className="job-error">Error: {job.error_code}</small>}</div><em className={`job-status ${job.status}`}>{adminLabel(job.status)}</em></article>)}</div> : <div className="admin-empty"><Icon name="repository" size={24} /><p>No {filter === "all" ? "background jobs" : `${filter} jobs`} recorded.</p></div>}</section></section></AdminShell>;
}
