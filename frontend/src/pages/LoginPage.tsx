import { FormEvent, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { IconShield } from "../components/icons";
import { Alert, Button, Field, inputCls } from "../components/ui";
import { errorMessage } from "../lib/api";

export default function LoginPage() {
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
    } catch (err) {
      setError(errorMessage(err));
      setPassword("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col justify-center bg-gradient-to-br from-slate-900 via-slate-900 to-indigo-950 px-4 py-12">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-8 flex flex-col items-center text-center">
          <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-500 text-white shadow-lg">
            <IconShield className="h-7 w-7" />
          </span>
          <h1 className="text-2xl font-semibold text-white">Incident Tracker</h1>
          <p className="mt-1 text-sm text-slate-400">Sign in to manage incidents and SLAs</p>
        </div>
        <form onSubmit={submit} className="space-y-5 rounded-2xl bg-white p-6 shadow-2xl sm:p-8" noValidate>
          {error && <Alert>{error}</Alert>}
          <Field label="Email" htmlFor="email">
            <input
              id="email"
              type="email"
              autoComplete="username"
              autoFocus
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={inputCls}
              placeholder="you@company.com"
            />
          </Field>
          <Field label="Password" htmlFor="password">
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={inputCls}
            />
          </Field>
          <Button type="submit" loading={busy} disabled={!email || !password} className="w-full">
            Sign in
          </Button>
          <p className="text-center text-xs text-slate-500">Access is by invitation. Ask an administrator if you need an account.</p>
        </form>
      </div>
    </div>
  );
}
