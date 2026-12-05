import Head from "next/head";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { AdminAuditEvent, AdminJob, AdminOverview, AdminUser } from "@/lib/types";

export default function AdminPage() {
  const { accessToken, loading, user } = useAuth();
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [jobs, setJobs] = useState<AdminJob[]>([]);
  const [events, setEvents] = useState<AdminAuditEvent[]>([]);
  const [message, setMessage] = useState("");
  const [busyUserId, setBusyUserId] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!accessToken) return;
    const [nextOverview, userResponse, jobResponse, eventResponse] = await Promise.all([
      apiRequest<AdminOverview>("/admin/overview", {}, accessToken),
      apiRequest<{ items: AdminUser[] }>("/admin/users", {}, accessToken),
      apiRequest<{ items: AdminJob[] }>("/admin/jobs", {}, accessToken),
      apiRequest<{ items: AdminAuditEvent[] }>("/admin/audit-events", {}, accessToken),
    ]);
    setOverview(nextOverview); setUsers(userResponse.items); setJobs(jobResponse.items); setEvents(eventResponse.items);
  }, [accessToken]);
  useEffect(() => { void load().catch((error) => setMessage(error instanceof Error ? error.message : "Administrator data could not be loaded")); }, [load]);
  async function updateUser(userId: string, changes: { role?: string; status?: string }) {
    if (!accessToken) return;
    setBusyUserId(userId); setMessage("");
    try { const updated = await apiRequest<AdminUser>(`/admin/users/${userId}`, { method: "PATCH", body: JSON.stringify(changes) }, accessToken); setUsers((items) => items.map((item) => item.user_id === userId ? updated : item)); await load(); }
    catch (error) { setMessage(error instanceof Error ? error.message : "User could not be updated"); }
    finally { setBusyUserId(null); }
  }
  if (loading) return <main className="boot-screen"><span className="spinner" />Loading administrator workspace…</main>;
  if (user?.role !== "administrator") return <main className="boot-screen">This workspace is available to administrators only.</main>;
  return <><Head><title>Administration | Inspectra</title></Head><main className="admin-page"><header className="analysis-header"><div><Link href="/" className="back-button">← Back to dashboard</Link><p className="eyebrow">Administrator workspace</p><h1>System management</h1><p className="subtle">Manage access roles and monitor repository, report, job, and audit activity.</p></div><Icon name="shield" size={34} /></header>
    {message && <div className="alert error">{message}</div>}
    {overview && <section className="admin-metric-grid"><article><span>Users</span><strong>{overview.users.total}</strong><small>{overview.users.developers} developers · {overview.users.reviewers} HR reviewers</small></article><article><span>Repositories</span><strong>{overview.repositories.total}</strong><small>{overview.repositories.ready} ready · {overview.repositories.failed} failed</small></article><article><span>Reports</span><strong>{overview.reports.total}</strong><small>{overview.reports.submitted} awaiting review · {overview.reports.approved} approved</small></article><article><span>Jobs</span><strong>{overview.jobs.active}</strong><small>active · {overview.jobs.failed} failed</small></article></section>}
    <section className="admin-panel"><h2>User access management</h2><p className="subtle">Approve an HR request by setting its status to Active. You cannot remove your own administrator access.</p><div className="admin-table">{users.map((item) => <article key={item.user_id}><div><strong>{item.name}</strong><small>{item.email}{item.role === "reviewer" && item.status === "pending" ? " · HR access requested" : ""}</small></div><label>Role<select disabled={busyUserId === item.user_id} value={item.role} onChange={(event) => void updateUser(item.user_id, { role: event.target.value })}><option value="developer">Common user</option><option value="reviewer">HR recruiter</option><option value="administrator">Administrator</option></select></label><label>Status<select disabled={busyUserId === item.user_id} value={item.status} onChange={(event) => void updateUser(item.user_id, { status: event.target.value })}><option value="pending">Pending approval</option><option value="active">Active</option><option value="inactive">Inactive</option></select></label></article>)}</div></section>
    <div className="admin-lower-grid"><section className="admin-panel"><h2>Recent jobs</h2>{jobs.length ? jobs.slice(0, 8).map((job) => <p className="admin-row" key={job.job_id}><b>{job.job_type}</b><span>{job.status} · {job.progress_percent}% {job.error_code ? `· ${job.error_code}` : ""}</span></p>) : <p className="subtle">No jobs recorded.</p>}</section><section className="admin-panel"><h2>Audit activity</h2>{events.length ? events.slice(0, 8).map((event) => <p className="admin-row" key={event.id}><b>{event.action}</b><span>{event.actor_name ?? "System"} · {new Date(event.created_at).toLocaleString()}</span></p>) : <p className="subtle">No audit events recorded.</p>}</section></div>
  </main></>;
}
