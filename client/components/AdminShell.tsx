import Head from "next/head";
import Link from "next/link";
import { useRouter } from "next/router";
import type { ReactNode } from "react";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";

export type AdminSection = "overview" | "hr-access" | "users" | "jobs" | "audit" | "notifications";

type AdminShellProps = {
  active: AdminSection;
  title: string;
  children: ReactNode;
};

const navigation: { id: AdminSection; href: string; label: string; icon: string }[] = [
  { id: "overview", href: "/admin", label: "System overview", icon: "activity" },
  { id: "hr-access", href: "/admin/hr-access", label: "HR access requests", icon: "shield" },
  { id: "users", href: "/admin/users", label: "User management", icon: "users" },
  { id: "jobs", href: "/admin/jobs", label: "Background jobs", icon: "repository" },
  { id: "audit", href: "/admin/audit", label: "Audit activity", icon: "check" },
  { id: "notifications", href: "/admin/notifications", label: "Notifications", icon: "activity" },
];

export function AdminShell({ active, title, children }: AdminShellProps) {
  const { loading, user, logout } = useAuth();
  const router = useRouter();

  if (loading) return <main className="boot-screen"><span className="spinner" />Loading administrator workspace…</main>;
  if (user?.role !== "administrator") return <main className="boot-screen">This workspace is available to administrators only.</main>;

  async function signOut() {
    await logout();
    await router.push("/");
  }

  return <>
    <Head><title>{title} | Inspectra</title></Head>
    <div className="admin-shell">
      <aside className="admin-sidebar">
        <Link href="/admin" className="admin-brand"><span><Icon name="shield" size={20} /></span><p><b>Inspectra Control</b><small>Administrator workspace</small></p></Link>
        <nav aria-label="Administrator navigation">
          <p>Workspace</p>
          {navigation.map((item) => <Link key={item.id} href={item.href} className={active === item.id ? "active" : ""}><Icon name={item.icon} size={19} /><span>{item.label}</span></Link>)}
        </nav>
        <div className="admin-sidebar-profile"><span className="admin-avatar">{user.name.slice(0, 1).toUpperCase()}</span><p><b>{user.name}</b><small>Administrator</small></p><button type="button" title="Sign out" onClick={() => void signOut()}><Icon name="logout" size={17} /></button></div>
      </aside>
      <main className="admin-workspace">{children}</main>
    </div>
  </>;
}
