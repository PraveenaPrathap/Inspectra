import Head from "next/head";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, downloadFile } from "@/lib/api";
import { RecruiterSidebar } from "@/pages/recruiter";

type Application = {
  application_id: string;
  applicant: { name: string; email: string };
  job: { title: string; company_name: string; location: string | null };
  cv_url: string;
  portfolio_url: string | null;
  status: "submitted" | "under_review" | "interview_invited" | "rejected";
  repositories: { name: string; url: string; status: string }[];
};

const label = (value: string) => value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());

export default function CandidatesPage() {
  const { user, accessToken, loading } = useAuth();
  const [applications, setApplications] = useState<Application[]>([]);
  const [filter, setFilter] = useState<"all" | Application["status"]>("all");
  const [busyId, setBusyId] = useState("");
  const [message, setMessage] = useState("");

  async function loadApplications() {
    if (!accessToken) return;
    const response = await apiRequest<{ items: Application[] }>("/opportunities/applications", {}, accessToken);
    setApplications(response.items);
  }

  useEffect(() => {
    if (accessToken && user?.role === "reviewer") void loadApplications().catch((error) => setMessage(error instanceof Error ? error.message : "Candidates could not be loaded."));
  }, [accessToken, user?.role]);

  async function openCv(cvUrl: string) {
    try {
      if (!cvUrl.startsWith("cv-file:")) { window.open(cvUrl, "_blank", "noopener,noreferrer"); return; }
      const viewer = window.open("", "_blank");
      if (viewer) viewer.opener = null;
      const blob = await downloadFile(`/opportunities/cv/${cvUrl.slice("cv-file:".length)}`, accessToken);
      const objectUrl = URL.createObjectURL(blob);
      if (viewer) viewer.location.replace(objectUrl); else window.location.assign(objectUrl);
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
    } catch (error) { setMessage(error instanceof Error ? error.message : "CV could not be opened."); }
  }

  async function decide(applicationId: string, decision: "interview_invited" | "rejected") {
    if (!accessToken) return;
    setBusyId(applicationId);
    try {
      await apiRequest(`/opportunities/applications/${applicationId}/decision`, { method: "POST", body: JSON.stringify({ decision }) }, accessToken);
      setMessage(decision === "interview_invited" ? "Interview invitation sent to the candidate." : "Candidate was notified of the decision.");
      await loadApplications();
    } catch (error) { setMessage(error instanceof Error ? error.message : "Candidate decision could not be saved."); } finally { setBusyId(""); }
  }

  const visibleApplications = useMemo(() => filter === "all" ? applications : applications.filter((application) => application.status === filter), [applications, filter]);
  const pendingCount = applications.filter((application) => application.status === "submitted").length;
  if (loading) return <main className="boot-screen">Loading candidates…</main>;
  if (user?.role !== "reviewer") return <main className="boot-screen">Candidate review is available to approved recruiters.</main>;

  return <><Head><title>Candidates | Inspectra</title></Head><div className="recruiter-dashboard"><RecruiterSidebar active="candidates" candidateCount={applications.length} /><main className="recruiter-workspace candidates-workspace"><header className="recruiter-header"><div><p className="eyebrow">Candidate management</p><h1>Candidates</h1><p>Review everyone who applied to your opportunities, including their CV, portfolio, and verified repository evidence.</p></div><Link className="secondary-button" href="/recruiter">Recruiter dashboard</Link></header>{message && <div className="alert success">{message}</div>}<section className="candidate-summary"><article><span>Total candidates</span><strong>{applications.length}</strong><small>Across all your vacancies</small></article><article><span>Awaiting decision</span><strong>{pendingCount}</strong><small>Ready for your review</small></article><article><span>Interview invited</span><strong>{applications.filter((application) => application.status === "interview_invited").length}</strong><small>Candidate notified</small></article></section><div className="candidate-filter" role="tablist">{(["all", "submitted", "interview_invited", "rejected"] as const).map((value) => <button key={value} type="button" className={filter === value ? "active" : ""} onClick={() => setFilter(value)}>{value === "all" ? "All candidates" : label(value)}{value === "all" ? ` (${applications.length})` : ` (${applications.filter((application) => application.status === value).length})`}</button>)}</div>{visibleApplications.length ? <section className="candidate-directory">{visibleApplications.map((application) => <article key={application.application_id}><div className="candidate-directory-main"><div className="candidate-avatar">{application.applicant.name.slice(0, 1).toUpperCase()}</div><div><h2>{application.applicant.name}</h2><p>{application.applicant.email} <span className={`application-status ${application.status}`}>{label(application.status)}</span></p><strong>Applied for: {application.job.title}</strong><small>{application.job.company_name}{application.job.location ? ` · ${application.job.location}` : ""}</small><div className="candidate-repositories">{application.repositories.map((repository) => <a key={repository.url} href={repository.url} target="_blank" rel="noreferrer">{repository.name}</a>)}</div></div></div><div className="candidate-directory-links"><button type="button" className="candidate-action-button cv-button" onClick={() => void openCv(application.cv_url)}><Icon name="repository" size={14} />Open CV</button>{application.portfolio_url && <a className="candidate-action-button portfolio-button" href={application.portfolio_url} target="_blank" rel="noreferrer">Portfolio</a>}<Link className="candidate-action-button evidence-button" href={`/analyses?applicationId=${application.application_id}`}><Icon name="activity" size={14} />Inspect evidence</Link></div><div className="candidate-actions"><button className="secondary-button" disabled={busyId === application.application_id || application.status !== "submitted"} onClick={() => void decide(application.application_id, "rejected")}>Reject</button><button className="primary-button" disabled={busyId === application.application_id || application.status !== "submitted"} onClick={() => void decide(application.application_id, "interview_invited")}>{busyId === application.application_id ? "Saving…" : "Invite"}</button></div></article>)}</section> : <section className="recruiter-empty candidate-empty"><Icon name="users" size={28} /><h2>No candidates here yet</h2><p>{applications.length ? "No candidates match this filter." : "Applications to your posted opportunities will appear here."}</p><Link href="/recruiter" className="primary-button">View your vacancies</Link></section>}</main></div></>;
}
