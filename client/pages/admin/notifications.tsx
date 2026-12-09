import { useCallback, useEffect, useState } from "react";
import { AdminShell } from "@/components/AdminShell";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
type NotificationItem = { notification_id: string; title: string; message: string; read_at: string | null; created_at: string };
export default function AdminNotificationsPage() {
  const { accessToken } = useAuth(); const [items, setItems] = useState<NotificationItem[]>([]); const [message, setMessage] = useState("");
  const load = useCallback(async () => { if (!accessToken) return; setItems((await apiRequest<{ items: NotificationItem[] }>("/notifications", {}, accessToken)).items); }, [accessToken]);
  useEffect(() => { void load().catch((error) => setMessage(error instanceof Error ? error.message : "Notifications could not be loaded")); }, [load]);
  async function markRead(id: string) { if (!accessToken) return; try { const updated = await apiRequest<NotificationItem>(`/notifications/${id}/read`, { method: "POST" }, accessToken); setItems((current) => current.map((item) => item.notification_id === id ? updated : item)); } catch (error) { setMessage(error instanceof Error ? error.message : "Notification could not be updated"); } }
  return <AdminShell active="notifications" title="Notifications"><section className="admin-page"><header className="admin-hero"><div><p className="eyebrow">Administrator updates</p><h1>Notifications</h1><p>System messages, access-request updates, and other notifications for your administrator account.</p></div></header>{message && <div className="alert error">{message}</div>}<section className="admin-panel admin-notification-list"><div className="admin-panel-header"><div><span className="admin-section-kicker">Inbox</span><h2>Your notifications</h2></div></div>{items.length ? items.map((item) => <article className={item.read_at ? "" : "unread"} key={item.notification_id}><span><Icon name="activity" size={17} /></span><div><b>{item.title}</b><p>{item.message}</p><small>{new Date(item.created_at).toLocaleString()}</small></div>{!item.read_at && <button type="button" className="secondary-button" onClick={() => void markRead(item.notification_id)}>Mark read</button>}</article>) : <div className="admin-empty"><Icon name="activity" size={24} /><p>You have no notifications yet.</p></div>}</section></section></AdminShell>;
}
