import { useCallback, useEffect, useMemo, useState } from "react";
import { AdminShell } from "@/components/AdminShell";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import { adminLabel } from "@/lib/admin";
import type { AdminAuditEvent } from "@/lib/types";
export default function AdminAuditPage() {
  const { accessToken } = useAuth(); const [events, setEvents] = useState<AdminAuditEvent[]>([]); const [search, setSearch] = useState(""); const [message, setMessage] = useState("");
  const load = useCallback(async () => { if (!accessToken) return; setEvents((await apiRequest<{ items: AdminAuditEvent[] }>("/admin/audit-events", {}, accessToken)).items); }, [accessToken]);
  useEffect(() => { void load().catch((error) => setMessage(error instanceof Error ? error.message : "Audit activity could not be loaded")); }, [load]);
  const visible = useMemo(() => { const query = search.trim().toLowerCase(); return events.filter((event) => !query || `${event.action} ${event.actor_name ?? ""} ${event.resource_type}`.toLowerCase().includes(query)); }, [events, search]);
  return <AdminShell active="audit" title="Audit activity"><section className="admin-page"><header className="admin-hero"><div><p className="eyebrow">Traceability</p><h1>Audit activity</h1><p>Review important actions across users, recruiter approvals, reports, and platform resources.</p></div></header>{message && <div className="alert error">{message}</div>}<section className="admin-panel"><div className="admin-panel-header"><div><span className="admin-section-kicker">Activity log</span><h2>Recent platform actions</h2><p>See who performed an action and when it was recorded.</p></div><div className="admin-user-tools"><label><Icon name="search" size={15} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search activity" /></label></div></div>{visible.length ? <div className="admin-activity-list admin-audit-list">{visible.map((event) => <article key={event.id}><span className="audit-dot"><Icon name="check" size={12} /></span><div><b>{adminLabel(event.action)}</b><small>{event.actor_name ?? "System"} · {adminLabel(event.resource_type)} · {new Date(event.created_at).toLocaleString()}</small></div><em>{adminLabel(event.outcome)}</em></article>)}</div> : <div className="admin-empty"><Icon name="check" size={24} /><p>No audit events match this search.</p></div>}</section></section></AdminShell>;
}
