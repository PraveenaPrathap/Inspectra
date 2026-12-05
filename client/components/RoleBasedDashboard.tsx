import Head from "next/head";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { Repository } from "@/lib/types";
import { Dashboard as DeveloperDashboard } from "@/components/Dashboard";
import { RecruiterDashboardPage } from "@/pages/recruiter";

function DashboardCard({ title, value, note }: { title: string; value: string; note: string }) {
  return (
    <article className="summary-card">
      <p className="summary-label">{title}</p>
      <strong>{value}</strong>
      <small>{note}</small>
    </article>
  );
}

function SidebarProfile({ name, role, onLogout }: { name: string; role: string; onLogout: () => void }) {
  return <div className="profile"><span>{name.slice(0, 1).toUpperCase()}</span><p><strong>{name}</strong><small>{role === "reviewer" ? "HR reviewer" : role}</small></p><div className="profile-actions"><Link href="/account" className="secondary-button"><Icon name="shield" size={18} />Account</Link><button onClick={onLogout} title="Sign out"><Icon name="logout" size={18} /></button></div></div>;
}

function RoleBanner({ role }: { role: string }) {
  const copy =
    role === "reviewer"
      ? "Post opportunities, review candidate applications, and make evidence-based recruitment decisions."
      : "Monitor repository intake, background jobs, and system health across Inspectra.";

  return (
    <section className="hero-panel">
      <div>
        <p className="eyebrow">Role workspace</p>
        <h1>{role === "reviewer" ? "Recruiter dashboard" : "Administrator dashboard"}</h1>
        <p className="subtle">{copy}</p>
      </div>
      <div className="hero-icon">
        <Icon name={role === "reviewer" ? "shield" : "code"} size={36} />
      </div>
    </section>
  );
}

function RepositoryList({ title, repositories }: { title: string; repositories: Repository[] }) {
  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>{title}</h2>
          <p className="subtle">Most recent repositories in your workspace.</p>
        </div>
      </div>
      <div className="repo-table">
        {repositories.map((repo) => (
          <div key={repo.repository_id} className="repo-row">
            <span className="repo-main">
              <span className="repo-icon"><Icon name="repository" size={18} /></span>
              <span>
                <strong>{repo.owner_name}/{repo.repository_name}</strong>
                <small>{repo.status} · {repo.primary_language ?? "Pending"}</small>
              </span>
            </span>
            <span className={`status ${["ready", "completed"].includes(repo.status) ? "positive" : ["collecting", "queued", "running", "analyzing"].includes(repo.status) ? "active" : repo.status.includes("failed") ? "negative" : "neutral"}`}>
              {repo.status}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}

function emptyState(role: string) {
  return (
    <div className="empty-state">
      <div className="empty-icon"><Icon name="repository" size={28} /></div>
      <h3>No repositories available</h3>
      <p>{role === "reviewer" ? "A reviewer sees submissions once developers add repositories." : "The admin workspace will show repository and job status once data exists."}</p>
    </div>
  );
}

function useRepositorySummary(accessToken: string | null) {
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("\n");

  useEffect(() => {
    if (!accessToken) return;
    let active = true;

    (async () => {
      try {
        const result = await apiRequest<{ items: Repository[] }>('/repositories?page_size=100&sort=updated_at&order=desc', {}, accessToken);
        if (active) {
          setRepositories(result.items);
        }
      } catch (caught) {
        if (active) setError(caught instanceof Error ? caught.message : "Unable to load repositories");
      } finally {
        if (active) setLoading(false);
      }
    })();

    return () => {
      active = false;
    };
  }, [accessToken]);

  return { repositories, loading, error };
}

export function ReviewerDashboard() {
  const { accessToken, user, logout } = useAuth();
  const { repositories, loading, error } = useRepositorySummary(accessToken);

  const summary = useMemo(() => {
    const pending = repositories.filter((repo) => ["submitted", "collecting", "analyzing"].includes(repo.status)).length;
    const ready = repositories.filter((repo) => ["ready", "completed"].includes(repo.status)).length;
    const failed = repositories.filter((repo) => repo.status.includes("failed")).length;
    return { total: repositories.length, pending, ready, failed };
  }, [repositories]);

  return (
    <>
      <Head>
        <title>Reviewer | Inspectra</title>
      </Head>
      <div className="app-shell reviewer-shell">
        <aside className="sidebar">
          <div className="brand">
            <span className="brand-mark"><Icon name="shield" size={22} /></span>
            <span>Inspectra Review</span>
          </div>
          <nav>
            <p>HR workspace</p>
            <Link href="/recruiter" className="sidebar-link active"><Icon name="activity" />Recruiter portal</Link>
            <Link href="/opportunities" className="sidebar-link"><Icon name="users" />Public opportunities</Link>
            <Link href="/notifications" className="sidebar-link"><Icon name="check" />Notifications</Link>
            <Link href="/external-evaluations" className="sidebar-link"><Icon name="repository" />External evaluation</Link>
          </nav>
          <div className="sidebar-note">
            <Icon name="check" size={17} />
            <p><strong>Your vacancies</strong>Only you can review applications submitted to your job posts.</p>
          </div>
          {user && <SidebarProfile name={user.name} role={user.role} onLogout={() => void logout()} />}
        </aside>
        <main className="workspace">
          <RoleBanner role="reviewer" />
          <section className="summary-grid">
            <DashboardCard title="Repository visibility" value={String(summary.total)} note="Evidence sources available" />
            <DashboardCard title="Pending evidence" value={String(summary.pending)} note="Needs collection or analysis" />
            <DashboardCard title="Ready for review" value={String(summary.ready)} note="Evidence available" />
            <DashboardCard title="Failed items" value={String(summary.failed)} note="Needs troubleshooting" />
          </section>
          <section className="panel">
            <div className="panel-header">
              <div>
                <h2>Recruiter actions</h2>
                <p className="subtle">Publish roles, review applications, and notify candidates of your decision.</p>
              </div>
            </div>
            <div className="panel-grid">
              <article>
                <h3>Manage job applications</h3>
                <p>Open your recruiter portal to see the CV, portfolio, selected repositories, and evidence for each applicant.</p>
                <Link className="text-link" href="/recruiter">Open recruiter portal →</Link>
              </article>
              <article>
                <h3>Evaluate external repository</h3>
                <p>Add a candidate’s public GitHub URL, collect fresh evidence, and run Inspectra analysis yourself.</p>
                <Link className="text-link" href="/external-evaluations">Open external evaluation →</Link>
              </article>
              <article>
                <h3>Make a decision</h3>
                <p>Invite a candidate to interview or reject an application. Inspectra creates an in-app notification for them.</p>
              </article>
              <article>
                <h3>Track status</h3>
                <p>Monitor pending, ready, and failed repository collections so no candidate submission is overlooked.</p>
              </article>
            </div>
          </section>
          {loading ? (
            <div className="loading-card"><span className="spinner" />Loading repository list…</div>
          ) : error ? (
            <div className="alert error">{error}</div>
          ) : repositories.length > 0 ? (
            <RepositoryList title="Assigned repositories" repositories={repositories.slice(0, 6)} />
          ) : (
            emptyState("reviewer")
          )}
        </main>
      </div>
    </>
  );
}

function AdministratorDashboard() {
  const { accessToken, user, logout } = useAuth();
  const { repositories, loading, error } = useRepositorySummary(accessToken);

  const summary = useMemo(() => {
    const collecting = repositories.filter((repo) => ["submitted", "collecting", "analyzing"].includes(repo.status)).length;
    const completed = repositories.filter((repo) => ["ready", "completed"].includes(repo.status)).length;
    const failed = repositories.filter((repo) => repo.status.includes("failed")).length;
    return { total: repositories.length, collecting, completed, failed };
  }, [repositories]);

  return (
    <>
      <Head>
        <title>Admin | Inspectra</title>
      </Head>
      <div className="app-shell admin-shell">
        <aside className="sidebar">
          <div className="brand">
            <span className="brand-mark"><Icon name="shield" size={22} /></span>
            <span>Inspectra Admin</span>
          </div>
          <nav>
            <p>Administrator tools</p>
            <Link href="/admin" className="sidebar-link active"><Icon name="users" />System management</Link>
            <Link href="/reviews" className="sidebar-link"><Icon name="check" />Review queue</Link>
          </nav>
          <div className="sidebar-note">
            <Icon name="check" size={17} />
            <p><strong>System oversight</strong>Monitor intake, collection progress, and repository status across Inspectra.</p>
          </div>
          {user && <SidebarProfile name={user.name} role={user.role} onLogout={() => void logout()} />}
        </aside>
        <main className="workspace">
          <RoleBanner role="administrator" />
          <section className="summary-grid">
            <DashboardCard title="Repository intake" value={String(summary.total)} note="All submissions" />
            <DashboardCard title="In progress" value={String(summary.collecting)} note="Waiting for collection" />
            <DashboardCard title="Ready evidence" value={String(summary.completed)} note="Available for review" />
            <DashboardCard title="Failed collections" value={String(summary.failed)} note="Needs attention" />
          </section>
          <section className="panel">
            <div className="panel-header">
              <div>
                <h2>Administrator actions</h2>
                <p className="subtle">Manage intake and keep track of repository health across the platform.</p>
              </div>
            </div>
            <div className="panel-grid">
              <article>
                <h3>Monitor ingestion</h3>
                <p>Track repository submissions and ensure collection workers are processing items correctly.</p>
              </article>
              <article>
                <h3>Review jobs</h3>
                <p>Focus on active or failed synchronizations to keep evidence delivery fast and reliable.</p>
              </article>
              <article>
                <h3>Maintain compliance</h3>
                <p>Verify that only authorized users can access role-based dashboards and system resources.</p>
              </article>
            </div>
          </section>
          {loading ? (
            <div className="loading-card"><span className="spinner" />Loading repository data…</div>
          ) : error ? (
            <div className="alert error">{error}</div>
          ) : repositories.length > 0 ? (
            <RepositoryList title="Latest repository intake" repositories={repositories.slice(0, 6)} />
          ) : (
            emptyState("administrator")
          )}
        </main>
      </div>
    </>
  );
}

export function RoleBasedDashboard() {
  const { user } = useAuth();

  if (!user) return null;
  if (user.role === "reviewer") return <RecruiterDashboardPage />;
  if (user.role === "administrator") return <AdministratorDashboard />;
  return <DeveloperDashboard />;
}
