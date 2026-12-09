import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AdminShell } from "@/components/AdminShell";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { AdminOverview, AdminUser } from "@/lib/types";

export default function AdminPage() {
  const { accessToken } = useAuth();
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [pendingCount, setPendingCount] = useState(0);
  const [message, setMessage] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    if (!accessToken) return;
    const [nextOverview, users] = await Promise.all([
      apiRequest<AdminOverview>("/admin/overview", {}, accessToken),
      apiRequest<{ items: AdminUser[] }>("/admin/users", {}, accessToken),
    ]);
    setOverview(nextOverview);
    setPendingCount(users.items.filter((item) => item.role === "reviewer" && item.status === "pending").length);
  }, [accessToken]);

  useEffect(() => { void load().catch((error) => setMessage(error instanceof Error ? error.message : "System data could not be loaded")); }, [load]);

  async function refresh() {
    setRefreshing(true); setMessage("");
    try { await load(); setMessage("Latest system data loaded."); }
    catch (error) { setMessage(error instanceof Error ? error.message : "System data could not be refreshed"); }
    finally { setRefreshing(false); }
  }

  return <AdminShell active="overview" title="System overview"><section className="admin-page">
    <header className="admin-hero"><div><p className="eyebrow">Administrator workspace</p><h1>System overview</h1><p>Monitor the platform at a glance, then open the matching workspace section to take action.</p></div><div className="admin-hero-actions"><button className="secondary-button" type="button" onClick={() => void refresh()} disabled={refreshing}><Icon name="refresh" size={15} />{refreshing ? "Refreshing…" : "Refresh data"}</button><span><Icon name="shield" size={18} />Administrator</span></div></header>
    {message && <div className={message.includes("could not") ? "alert error" : "alert success"}>{message}</div>}
    {overview && <section className="admin-metric-grid admin-overview-cards">
      <Link href="/admin/users"><span><Icon name="users" size={15} />Total users</span><strong>{overview.users.total}</strong><small>{overview.users.developers} developers · {overview.users.reviewers} recruiters</small></Link>
      <Link href="/admin/hr-access" className={pendingCount ? "attention" : ""}><span><Icon name="shield" size={15} />HR access requests</span><strong>{pendingCount}</strong><small>{pendingCount ? "Recruiter approvals waiting" : "No approvals waiting"}</small></Link>
      <Link href="/admin/jobs"><span><Icon name="repository" size={15} />Ready / failed repositories</span><strong>{overview.repositories.ready} / {overview.repositories.failed}</strong><small>{overview.repositories.in_progress} currently synchronizing</small></Link>
      <Link href="/admin/audit"><span><Icon name="activity" size={15} />Reports & jobs</span><strong>{overview.reports.submitted}</strong><small>{overview.jobs.active} active jobs · {overview.jobs.failed} failed</small></Link>
    </section>}
    <section className="admin-panel admin-overview-guide"><div><span className="admin-section-kicker">Control center</span><h2>Choose a workspace</h2><p>Each task is intentionally separate, so the admin dashboard stays easy to review.</p></div><div className="admin-shortcuts">
      <Link href="/admin/hr-access"><Icon name="shield" size={18} /><span><b>Pending HR access</b><small>Approve or decline recruiter requests</small></span><Icon name="arrow" size={16} /></Link>
      <Link href="/admin/users"><Icon name="users" size={18} /><span><b>User management</b><small>Search users and change roles or access</small></span><Icon name="arrow" size={16} /></Link>
      <Link href="/admin/jobs"><Icon name="repository" size={18} /><span><b>Background jobs</b><small>Check repository sync and analysis status</small></span><Icon name="arrow" size={16} /></Link>
      <Link href="/admin/audit"><Icon name="check" size={18} /><span><b>Audit activity</b><small>Review important platform actions</small></span><Icon name="arrow" size={16} /></Link>
    </div></section>
  </section></AdminShell>;
}
