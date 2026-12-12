import { ReactNode } from "react";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import Layout from "./components/Layout";
import { ToastProvider } from "./components/toast";
import { Alert, Button, Card, Spinner } from "./components/ui";
import ChangePasswordPage from "./pages/ChangePasswordPage";
import DashboardPage from "./pages/DashboardPage";
import IncidentsPage from "./pages/IncidentsPage";
import LoginPage from "./pages/LoginPage";
import UsersPage from "./pages/UsersPage";
import { Link, Redirect, useLocation } from "./lib/router";

function Splash({ children }: { children?: ReactNode }) {
  return <div className="flex min-h-screen flex-col items-center justify-center gap-4 text-slate-500">{children ?? <Spinner className="h-7 w-7" />}</div>;
}

function Notice({ title, body }: { title: string; body: string }) {
  return (
    <Card className="mx-auto mt-10 max-w-md p-8 text-center">
      <h1 className="text-lg font-semibold text-slate-900">{title}</h1>
      <p className="mt-2 text-sm text-slate-500">{body}</p>
      <Link to="/" className="mt-5 inline-block text-sm font-medium text-indigo-600 hover:text-indigo-700">
        Back to dashboard
      </Link>
    </Card>
  );
}

function Routes() {
  const { status, user, can, retry } = useAuth();
  const { path, search } = useLocation();

  if (status === "loading") return <Splash />;
  if (status === "error")
    return (
      <Splash>
        <div className="w-full max-w-sm space-y-3 px-4">
          <Alert>The server cannot be reached right now.</Alert>
          <Button onClick={retry} className="w-full">
            Try again
          </Button>
        </div>
      </Splash>
    );
  if (status === "anon" || !user) return <LoginPage />; // the URL is kept, so users land where they were headed

  // Backend also refuses every other call until the password is changed; this is just the matching UI.
  if (user.must_change_password) return <ChangePasswordPage forced />;
  if (path === "/login") return <Redirect to="/" />;

  let page: ReactNode;
  if (path === "/") page = <DashboardPage />;
  else if (path === "/incidents") page = <IncidentsPage key={search} />;
  else if (path === "/change-password") page = <ChangePasswordPage forced={false} />;
  else if (path === "/admin/users") page = can("user:manage") ? <UsersPage /> : <Notice title="Access denied" body="Only administrators can manage users." />;
  else page = <Notice title="Page not found" body="The page you are looking for does not exist." />;

  return <Layout>{page}</Layout>;
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <Routes />
      </ToastProvider>
    </AuthProvider>
  );
}
