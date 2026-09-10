import { useEffect, useMemo, useState } from "react";
import Head from "next/head";
import { apiRequest } from "@/lib/api";
import { useToast } from "@/context/ToastContext";
import { useAuth } from "@/context/AuthContext";

type UserPayload = {
  name: string;
  github_username: string | null;
  email: string;
};

type SessionItem = {
  session_id: string;
  created_at: string;
  expires_at: string;
  last_used_at?: string | null;
  revoked_at?: string | null;
  user_agent?: string | null;
  ip_address?: string | null;
  current: boolean;
};

export default function AccountPage() {
  const toast = useToast();
  const { user } = useAuth();
  const [profile, setProfile] = useState<UserPayload | null>(null);
  const [busy, setBusy] = useState(false);
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    let mounted = true;

    apiRequest<UserPayload>("/users/me", { method: "GET" })
      .then((u) => {
        if (!mounted) return;
        setProfile({ name: u.name, github_username: u.github_username ?? null, email: u.email });
      })
      .catch(() => {
        toast.show("Unable to load profile.");
      });

    apiRequest<SessionItem[]>("/users/me/sessions", { method: "GET" })
      .then((list) => {
        if (!mounted) return;
        setSessions(list as SessionItem[]);
      })
      .catch(() => {
        toast.show("Unable to load active sessions.");
      });

    return () => { mounted = false; };
  }, [toast]);

  function validateProfile() {
    const errors: Record<string, string> = {};
    if (!profile?.name.trim()) errors.name = "Full name is required.";
    if (profile?.github_username && !/^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/.test(profile.github_username)) {
      errors.github_username = "GitHub username can only contain letters, numbers, and hyphens.";
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function saveProfile(e: React.FormEvent) {
    e.preventDefault();
    if (!profile || !validateProfile()) return;
    setBusy(true);
    try {
      const payload: any = { name: profile.name };
      if (profile.github_username !== null) payload.github_username = profile.github_username;
      const updated = await apiRequest<UserPayload>("/users/me", { method: "PATCH", body: JSON.stringify(payload) });
      setProfile({ name: updated.name, github_username: updated.github_username ?? null, email: updated.email });
      toast.show("Profile updated successfully.");
    } catch (err) {
      toast.show((err as Error).message ?? "Update failed.");
    } finally {
      setBusy(false);
    }
  }

  function validatePassword(values: Record<string, string>) {
    const errors: Record<string, string> = {};
    if (!values.current_password) errors.current_password = "Current password is required.";
    if (!values.new_password) {
      errors.new_password = "New password is required.";
    } else if (values.new_password.length < 12) {
      errors.new_password = "New password must be at least 12 characters.";
    }
    if (!values.new_password_confirmation) {
      errors.new_password_confirmation = "Please confirm your new password.";
    } else if (values.new_password !== values.new_password_confirmation) {
      errors.new_password_confirmation = "Passwords do not match.";
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function changePassword(e: React.FormEvent) {
    e.preventDefault();
    const form = new FormData(e.currentTarget as HTMLFormElement);
    const values = {
      current_password: String(form.get("current_password") ?? ""),
      new_password: String(form.get("new_password") ?? ""),
      new_password_confirmation: String(form.get("new_password_confirmation") ?? ""),
    };
    if (!validatePassword(values)) return;
    setBusy(true);
    try {
      await apiRequest<void>("/users/me/password", { method: "PUT", body: JSON.stringify(values) });
      toast.show("Password changed successfully.");
    } catch (err) {
      toast.show((err as Error).message ?? "Password change failed.");
    } finally {
      setBusy(false);
    }
  }

  async function revokeSession(sessionId: string) {
    const confirmed = window.confirm("Revoke this session? It will immediately sign out that device.");
    if (!confirmed) return;
    try {
      await apiRequest<void>(`/users/me/sessions/${sessionId}`, { method: "DELETE" });
      setSessions((s) => s.filter((x) => x.session_id !== sessionId));
      toast.show("Session revoked.");
    } catch (err) {
      toast.show((err as Error).message ?? "Unable to revoke session.");
    }
  }

  const profileLoaded = profile !== null;

  return (
    <>
      <Head><title>Account | Inspectra</title></Head>
      <main className="page">
        <header className="page-header">
          <h1>Account</h1>
          <p className="subtle">Manage your profile, password and active sessions.</p>
        </header>

        <section className="card">
          <div className="card-header">
            <h2>Profile</h2>
            <p className="subtle">Update your display name and GitHub username.</p>
          </div>
          {profileLoaded ? (
            <form onSubmit={saveProfile} className="stack-form" noValidate>
              <label htmlFor="profile-name">Full name
                <input id="profile-name" value={profile?.name ?? ""} onChange={(e) => setProfile((p) => p ? { ...p, name: e.target.value } : p)} required minLength={2} maxLength={100} aria-invalid={!!fieldErrors.name} aria-describedby={fieldErrors.name ? "profile-name-error" : undefined} />
                {fieldErrors.name && <span className="field-error" id="profile-name-error">{fieldErrors.name}</span>}
              </label>
              <label htmlFor="profile-github">GitHub username (optional)
                <input id="profile-github" value={profile?.github_username ?? ""} onChange={(e) => setProfile((p) => p ? { ...p, github_username: e.target.value || null } : p)} placeholder="github username" aria-invalid={!!fieldErrors.github_username} aria-describedby={fieldErrors.github_username ? "profile-github-error" : undefined} />
                {fieldErrors.github_username && <span className="field-error" id="profile-github-error">{fieldErrors.github_username}</span>}
              </label>
              <label htmlFor="profile-email">Email address
                <input id="profile-email" value={profile?.email ?? ""} readOnly disabled />
              </label>
              <div className="actions">
                <button className="primary-button" disabled={busy}>{busy ? "Saving…" : "Save profile"}</button>
              </div>
            </form>
          ) : (
            <p>Loading profile…</p>
          )}
        </section>

        <section className="card">
          <div className="card-header">
            <h2>Change password</h2>
            <p className="subtle">Choose a strong password and revoke other sessions automatically.</p>
          </div>
          <form onSubmit={changePassword} className="stack-form" noValidate>
            <label htmlFor="current-password">Current password
              <input id="current-password" type="password" name="current_password" required aria-invalid={!!fieldErrors.current_password} aria-describedby={fieldErrors.current_password ? "current-password-error" : undefined} />
              {fieldErrors.current_password && <span className="field-error" id="current-password-error">{fieldErrors.current_password}</span>}
            </label>
            <label htmlFor="new-password">New password
              <input id="new-password" type="password" name="new_password" required minLength={12} aria-invalid={!!fieldErrors.new_password} aria-describedby={fieldErrors.new_password ? "new-password-error" : "new-password-help"} />
              <span className="helper-text" id="new-password-help">At least 12 characters.</span>
              {fieldErrors.new_password && <span className="field-error" id="new-password-error">{fieldErrors.new_password}</span>}
            </label>
            <label htmlFor="new-password-confirmation">Confirm new password
              <input id="new-password-confirmation" type="password" name="new_password_confirmation" required minLength={12} aria-invalid={!!fieldErrors.new_password_confirmation} aria-describedby={fieldErrors.new_password_confirmation ? "new-password-confirmation-error" : undefined} />
              {fieldErrors.new_password_confirmation && <span className="field-error" id="new-password-confirmation-error">{fieldErrors.new_password_confirmation}</span>}
            </label>
            <div className="actions">
              <button className="primary-button" disabled={busy}>{busy ? "Please wait…" : "Change password"}</button>
            </div>
          </form>
        </section>

        <section className="card">
          <div className="card-header">
            <h2>Active sessions</h2>
            <p className="subtle">Revoke any session that you do not recognize.</p>
          </div>
          {sessions.length === 0 ? (
            <p>No sessions found.</p>
          ) : (
            <table className="table">
              <caption className="sr-only">Active sessions</caption>
              <thead>
                <tr>
                  <th scope="col">Created</th>
                  <th scope="col">Last used</th>
                  <th scope="col">IP</th>
                  <th scope="col">User agent</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {sessions.map((s) => (
                  <tr key={s.session_id}>
                    <td>{new Date(s.created_at).toLocaleString()}</td>
                    <td>{s.last_used_at ? new Date(s.last_used_at).toLocaleString() : "—"}</td>
                    <td>{s.ip_address ?? "—"}</td>
                    <td style={{ maxWidth: 360, overflow: "hidden", textOverflow: "ellipsis" }}>{s.user_agent ?? "—"}</td>
                    <td>
                      {s.current ? (
                        <em>Current</em>
                      ) : (
                        <button type="button" className="secondary-button" onClick={() => revokeSession(s.session_id)}>
                          Revoke
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </main>
    </>
  );
}
