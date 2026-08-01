import { AuthScreen } from "@/components/AuthScreen";
import { Dashboard } from "@/components/Dashboard";
import { useAuth } from "@/context/AuthContext";

export default function Home() {
  const { user, loading } = useAuth();
  if (loading) return <main className="boot-screen"><span className="spinner" /><p>Preparing Inspectra…</p></main>;
  return user ? <Dashboard /> : <AuthScreen />;
}
