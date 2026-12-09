import { useCallback, useEffect, useState } from "react";
import { AdminShell } from "@/components/AdminShell";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { AdminUser } from "@/lib/types";

export default function HrAccessPage() {
  const { accessToken } = useAuth();
  const [requests, setRequests] = useState<AdminUser[]>([]);
  const [message, setMessage] = useState("");
  const [busyUserId, setBusyUserId] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!accessToken) return;
    const response = await apiRequest<{ items: AdminUser[] }>("/admin/users", {}, accessToken);
    setRequests(response.items.filter((user) => user.role === "reviewer" && user.status === "pending"));
  }, [accessToken]);
  useEffect(() => { void load().catch((error) => setMessage(error instanceof Error ? error.message : "HR requests could not be loaded")); }, [load]);
  async function update(userId: string, status: "active" | "inactive") {
    if (!accessToken) return;
    setBusyUserId(userId); setMessage("");
    try {
      await apiRequest<AdminUser>(`/admin/users/${userId}`, { method: "PATCH", body: JSON.stringify({ status }) }, accessToken);
      setRequests((items) => items.filter((item) => item.user_id !== userId));
      setMessage(status === "active" ? "Recruiter access approved." : "Recruiter request declined.");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Access request could not be updated"); }
    finally { setBusyUserId(null); }
  }
  return <AdminShell active="hr-access" title="HR access requests"><section className="admin-page">
    <header className="admin-hero"><div><p className="eyebrow">Access control</p><h1>Pending HR recruiter access</h1><p>Approve verified HR accounts to unlock the recruiter portal and opportunity posting.</p></div></header>
    {message && <div className={message.includes("could not") ? "alert error" : "alert success"}>{message}</div>}
    <section className="admin-panel admin-request-list"><div className="admin-panel-header"><div><span className="admin-section-kicker">Recruiter registration</span><h2>{requests.length} request{requests.length === 1 ? "" : "s"} awaiting review</h2><p>Check the applicant details before granting recruiter access.</p></div></div>
      {requests.length ? <div className="pending-approvals">{requests.map((item) => <article key={item.user_id}><span className="admin-avatar">{item.name.slice(0, 1).toUpperCase()}</span><p><b>{item.name}</b><small>{item.email}</small><small>Registered {new Date(item.created_at).toLocaleDateString()}</small></p><div className="admin-request-actions"><button className="secondary-button" type="button" disabled={busyUserId === item.user_id} onClick={() => void update(item.user_id, "inactive")}>Decline</button><button className="primary-button" type="button" disabled={busyUserId === item.user_id} onClick={() => void update(item.user_id, "active")}>{busyUserId === item.user_id ? "Updating…" : "Approve access"}</button></div></article>)}</div> : <div className="admin-empty"><Icon name="check" size={25} /><p>No pending HR recruiter access requests.</p></div>}
    </section>
  </section></AdminShell>;
}
