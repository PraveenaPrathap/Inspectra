import Link from "next/link";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";

type DeveloperSection = "repositories" | "analyses" | "reports" | "opportunities" | "notifications";

export function DeveloperSidebar({ active }: { active: DeveloperSection }) {
  const { user, logout } = useAuth();
  if (!user) return null;

  const linkClass = (section: DeveloperSection) => `sidebar-link${active === section ? " active" : ""}`;

  return <aside className="sidebar">
    <div className="brand"><span className="brand-mark"><Icon name="shield" size={22} /></span><span>Inspectra</span></div>
    <nav>
      <p>Workspace</p>
      <Link href="/" className={linkClass("repositories")}><Icon name="repository" />Repositories<small>Manage evidence</small></Link>
      <Link href="/analyses" className={linkClass("analyses")}><Icon name="activity" />Analyses<small>Scores &amp; findings</small></Link>
      <Link href="/reports" className={linkClass("reports")}><Icon name="shield" />Reports<small>Project reports</small></Link>
      <p>Career</p>
      <Link href="/opportunities" className={linkClass("opportunities")}><Icon name="users" />Job opportunities<small>Browse and apply</small></Link>
      <Link href="/notifications" className={linkClass("notifications")}><Icon name="check" />Notifications<small>Application updates</small></Link>
    </nav>
    <div className="sidebar-note"><Icon name="check" size={17} /><p><strong>Evidence-first</strong>Every saved result is tied to repository evidence.</p></div>
    <div className="profile"><span>{user.name.slice(0, 1).toUpperCase()}</span><p><strong>{user.name}</strong><small>Common user</small></p><div className="profile-actions"><Link href="/account" className="secondary-button"><Icon name="shield" size={18} />Account</Link><button onClick={() => void logout()} title="Sign out"><Icon name="logout" size={18} /></button></div></div>
  </aside>;
}
