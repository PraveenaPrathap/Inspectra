import Head from "next/head";
import Link from "next/link";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import { DeveloperSidebar } from "@/components/DeveloperSidebar";
import { RecruiterSidebar } from "@/pages/recruiter";

type Opportunity = { job_id: string; title: string; company_name: string; location: string | null; description: string; posted_by: string };
type Repo = { repository_id: string; owner_name: string; repository_name: string; status: string };
const MAX_CV_BYTES = 5 * 1024 * 1024;

function fileAsBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("The CV file could not be read."));
    reader.onload = () => {
      const result = reader.result;
      if (typeof result !== "string" || !result.includes(",")) return reject(new Error("The CV file could not be read."));
      resolve(result.split(",", 2)[1]);
    };
    reader.readAsDataURL(file);
  });
}

export default function OpportunitiesPage() {
  const { user, accessToken, loading } = useAuth();
  const [jobs, setJobs] = useState<Opportunity[]>([]);
  const [repos, setRepos] = useState<Repo[]>([]);
  const [selected, setSelected] = useState<Opportunity | null>(null);
  const [cvFile, setCvFile] = useState<File | null>(null);
  const [portfolio, setPortfolio] = useState("");
  const [repositoryToAdd, setRepositoryToAdd] = useState("");
  const [newRepositoryUrl, setNewRepositoryUrl] = useState("");
  const [ids, setIds] = useState<string[]>([]);
  const [addingRepository, setAddingRepository] = useState(false);
  const [applicationBusy, setApplicationBusy] = useState(false);
  const [applicationError, setApplicationError] = useState("");
  const [message, setMessage] = useState("");
  const [showPostForm, setShowPostForm] = useState(false);
  const [postBusy, setPostBusy] = useState(false);
  const [postForm, setPostForm] = useState({ title: "", company_name: "", location: "", description: "" });

  useEffect(() => {
    void apiRequest<{ items: Opportunity[] }>("/opportunities").then((response) => setJobs(response.items)).catch((error) => setMessage(error.message));
  }, []);
  useEffect(() => {
    if (accessToken && user?.role === "developer") void apiRequest<{ items: Repo[] }>("/repositories?page_size=100", {}, accessToken).then((response) => setRepos(response.items));
  }, [accessToken, user?.role]);

  const availableRepositories = repos.filter((repo) => !ids.includes(repo.repository_id));
  const selectedRepositories = repos.filter((repo) => ids.includes(repo.repository_id));

  function openApplication(job: Opportunity) { setSelected(job); setCvFile(null); setPortfolio(""); setRepositoryToAdd(""); setNewRepositoryUrl(""); setIds([]); setApplicationError(""); }
  function addRepository() { if (!repositoryToAdd) return; setIds((current) => [...current, repositoryToAdd]); setRepositoryToAdd(""); }
  async function addNewRepository() {
    if (!accessToken || !newRepositoryUrl.trim()) return;
    setAddingRepository(true); setApplicationError("");
    try {
      const repository = await apiRequest<Repo>("/repositories", { method: "POST", body: JSON.stringify({ github_url: newRepositoryUrl.trim() }) }, accessToken);
      setRepos((current) => current.some((item) => item.repository_id === repository.repository_id) ? current : [repository, ...current]);
      setIds((current) => current.includes(repository.repository_id) ? current : [...current, repository.repository_id]);
      setNewRepositoryUrl("");
      try { await apiRequest(`/repositories/${repository.repository_id}/sync`, { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() } }, accessToken); }
      catch { /* The repository remains attached and can be synchronized later from the workspace. */ }
    } catch (error) { setApplicationError(error instanceof Error ? error.message : "Repository could not be added."); }
    finally { setAddingRepository(false); }
  }
  function chooseCv(file: File | null) {
    if (!file) return;
    const extension = file.name.split(".").pop()?.toLowerCase();
    if (!extension || !["pdf", "doc", "docx"].includes(extension)) { setApplicationError("Please choose a PDF, DOC, or DOCX CV file."); return; }
    if (file.size > MAX_CV_BYTES) { setApplicationError("The CV file must be 5 MB or smaller."); return; }
    setCvFile(file); setApplicationError("");
  }
  async function apply(event: FormEvent) {
    event.preventDefault(); if (!accessToken || !selected || !cvFile || !ids.length) return;
    setApplicationBusy(true); setApplicationError("");
    try {
      const upload = await apiRequest<{ cv_url: string }>("/opportunities/cv-upload", { method: "POST", body: JSON.stringify({ file_name: cvFile.name, content_base64: await fileAsBase64(cvFile) }) }, accessToken);
      await apiRequest(`/opportunities/${selected.job_id}/apply`, { method: "POST", body: JSON.stringify({ cv_url: upload.cv_url, portfolio_url: portfolio || null, repository_ids: ids }) }, accessToken);
      setMessage("Application submitted. The recruiter has been notified."); setSelected(null);
    } catch (error) { setApplicationError(error instanceof Error ? error.message : "Application failed"); } finally { setApplicationBusy(false); }
  }
  async function publishOpportunity(event: FormEvent) {
    event.preventDefault(); if (!accessToken) return; setPostBusy(true);
    try {
      await apiRequest("/opportunities", { method: "POST", body: JSON.stringify({ ...postForm, location: postForm.location || null }) }, accessToken);
      setPostForm({ title: "", company_name: "", location: "", description: "" }); setShowPostForm(false); setMessage("Opportunity published successfully.");
      const response = await apiRequest<{ items: Opportunity[] }>("/opportunities"); setJobs(response.items);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Could not publish opportunity."); } finally { setPostBusy(false); }
  }
  if (loading) return <main className="boot-screen">Loading opportunities…</main>;

  const cards = <div className="opportunity-grid">{jobs.map((job) => <article key={job.job_id}><p className="eyebrow">{job.company_name}</p><h2>{job.title}</h2><small>{job.location || "Location not specified"} · Posted by {job.posted_by}</small><p>{job.description}</p>{user?.role === "developer" ? <button className="primary-button" onClick={() => openApplication(job)}>Apply with evidence</button> : user?.role === "reviewer" ? <Link className="secondary-button" href="/recruiter">Manage in recruiter portal</Link> : <Link className="primary-button" href="/auth">Sign in to apply</Link>}</article>)}</div>;
  const empty = !jobs.length && <section className="empty-state"><h3>No open opportunities</h3><p>Approved recruiters can publish roles from the Recruiter Portal.</p></section>;
  const applicationModal = selected && <div className="modal-backdrop" onMouseDown={() => setSelected(null)}>
    <form className="modal stack-form application-modal" onSubmit={apply} onMouseDown={(event) => event.stopPropagation()}>
      <button type="button" className="close-button" onClick={() => setSelected(null)}>×</button>
      <p className="eyebrow">Apply to {selected.title}</p>
      <h2>{selected.company_name}</h2>
      <div className="application-documents">
        <label>CV file<input type="file" accept=".pdf,.doc,.docx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={(event) => chooseCv(event.target.files?.[0] ?? null)} required /><small>{cvFile ? `${cvFile.name} selected` : "PDF, DOC, or DOCX · maximum 5 MB"}</small></label>
        <label>Portfolio link <span>(optional)</span><input type="url" value={portfolio} onChange={(event) => setPortfolio(event.target.value)} placeholder="https://your-portfolio.example" /></label>
      </div>
      <section className="application-repositories">
        <header><div><p className="repository-section-title">Repositories</p><small>Attach one or more projects to support your application.</small></div><span>{selectedRepositories.length} added</span></header>
        <div className="repository-source">
          <div className="repository-source-heading"><b>1</b><div><strong>Choose from your workspace</strong><small>Your existing repositories appear in this list.</small></div></div>
          {availableRepositories.length ? <div className="repository-adder"><select id="application-repository" value={repositoryToAdd} onChange={(event) => setRepositoryToAdd(event.target.value)}><option value="">Choose a saved repository</option>{availableRepositories.map((repo) => <option key={repo.repository_id} value={repo.repository_id}>{repo.owner_name}/{repo.repository_name} · {repo.status.replaceAll("_", " ")}</option>)}</select><button type="button" className="secondary-button" onClick={addRepository} disabled={!repositoryToAdd}>Add</button></div> : <p className="repository-empty">All your saved repositories are already attached.</p>}
        </div>
        <div className="repository-divider"><span>or</span></div>
        <div className="repository-source">
          <div className="repository-source-heading"><b>2</b><div><strong>Add a new GitHub repository</strong><small>It will be saved and synchronized in the background.</small></div></div>
          <div className="repository-url-adder"><input type="url" value={newRepositoryUrl} onChange={(event) => setNewRepositoryUrl(event.target.value)} placeholder="https://github.com/owner/repository" aria-label="New public GitHub repository URL" /><button type="button" className="secondary-button" onClick={() => void addNewRepository()} disabled={addingRepository || !newRepositoryUrl.trim()}>{addingRepository ? "Adding…" : "Add URL"}</button></div>
        </div>
        {selectedRepositories.length ? <div className="selected-repositories">{selectedRepositories.map((repo) => <span key={repo.repository_id}>{repo.owner_name}/{repo.repository_name}<em>{repo.status.replaceAll("_", " ")}</em><button type="button" aria-label={`Remove ${repo.repository_name}`} onClick={() => setIds((current) => current.filter((id) => id !== repo.repository_id))}>×</button></span>)}</div> : <p className="repository-empty">No repository attached yet.</p>}
      </section>
      {applicationError && <div className="alert error">{applicationError}</div>}
      <button className="primary-button" disabled={applicationBusy || !cvFile || !ids.length}>{applicationBusy ? "Submitting…" : "Submit application"}</button>
    </form>
  </div>;
  const postModal = showPostForm && <div className="modal-backdrop"><form className="modal stack-form" onSubmit={publishOpportunity}><button type="button" className="close-button" onClick={() => setShowPostForm(false)}>×</button><p className="eyebrow">Recruiter opportunity</p><h2>Post a new opportunity</h2><label>Job title<input required value={postForm.title} onChange={(event) => setPostForm({ ...postForm, title: event.target.value })} /></label><label>Company name<input required value={postForm.company_name} onChange={(event) => setPostForm({ ...postForm, company_name: event.target.value })} /></label><label>Location<input value={postForm.location} onChange={(event) => setPostForm({ ...postForm, location: event.target.value })} /></label><label>Job description<textarea required minLength={20} value={postForm.description} onChange={(event) => setPostForm({ ...postForm, description: event.target.value })} /></label><button className="primary-button" disabled={postBusy}>{postBusy ? "Publishing…" : "Post opportunity"}</button></form></div>;
  if (user?.role === "reviewer") return <><Head><title>Public opportunities | Inspectra</title></Head><div className="recruiter-dashboard"><RecruiterSidebar active="opportunities" opportunityCount={jobs.length} /><main className="recruiter-workspace recruiter-opportunities"><header className="recruiter-header"><div><h1>Public opportunities</h1><p>These are the vacancies candidates can browse and apply to. Your own vacancies can be managed from the recruiter portal.</p></div><div><button className="primary-button" type="button" onClick={() => setShowPostForm(true)}>Post opportunity</button><Link className="secondary-button" href="/recruiter">Recruiter dashboard</Link></div></header>{message && <div className="alert success">{message}</div>}{cards}{empty}</main>{postModal}</div></>;
  const opportunitiesWorkspace = <main className="opportunities-page"><header className="analysis-header"><div><Link href="/" className="back-button">← Back to workspace</Link><p className="eyebrow">Recruitment opportunities</p><h1>Find roles that value evidence.</h1><p className="subtle">Apply with your CV, optional portfolio, and evidence-ready GitHub repositories.</p></div></header>{message && <div className="alert success">{message}</div>}{cards}{empty}{applicationModal}</main>;
  if (user?.role !== "developer") return <><Head><title>Opportunities | Inspectra</title></Head>{opportunitiesWorkspace}</>;
  return <><Head><title>Opportunities | Inspectra</title></Head><div className="app-shell"><DeveloperSidebar active="opportunities" /><div className="workspace">{opportunitiesWorkspace}</div></div></>;
}
