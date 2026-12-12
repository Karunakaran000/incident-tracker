import { FormEvent, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Alert, Button, Card, Field, inputCls } from "../components/ui";
import { useToast } from "../components/toast";
import { api, errorMessage } from "../lib/api";
import { navigate } from "../lib/router";
import type { AuthPayload } from "../types";

export default function ChangePasswordPage({ forced }: { forced: boolean }) {
  const { applyAuth, logout } = useAuth();
  const toast = useToast();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    if (next !== confirm) {
      setError("The new passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      applyAuth(await api<AuthPayload>("/auth/change-password", { method: "POST", body: { current_password: current, new_password: next } }));
      toast.success("Password updated. Other devices have been signed out.");
      navigate("/", true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const form = (
    <Card className="mx-auto w-full max-w-md p-6 sm:p-8">
      <h1 className="text-lg font-semibold text-slate-900">{forced ? "Set a new password" : "Change password"}</h1>
      <p className="mt-1 text-sm text-slate-500">
        {forced ? "An administrator set a temporary password. Choose your own to continue." : "Changing your password signs out all your other devices."}
      </p>
      <form onSubmit={submit} className="mt-6 space-y-5">
        {error && <Alert>{error}</Alert>}
        <Field label="Current password" htmlFor="current">
          <input id="current" type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} className={inputCls} />
        </Field>
        <Field label="New password" htmlFor="next" hint="At least 12 characters. A passphrase of several words works well.">
          <input id="next" type="password" autoComplete="new-password" required minLength={12} value={next} onChange={(e) => setNext(e.target.value)} className={inputCls} />
        </Field>
        <Field label="Confirm new password" htmlFor="confirm">
          <input id="confirm" type="password" autoComplete="new-password" required value={confirm} onChange={(e) => setConfirm(e.target.value)} className={inputCls} />
        </Field>
        <div className="flex items-center justify-between gap-3">
          {forced ? (
            <Button variant="ghost" onClick={() => void logout()}>
              Sign out
            </Button>
          ) : (
            <Button variant="ghost" onClick={() => navigate("/")}>
              Cancel
            </Button>
          )}
          <Button type="submit" loading={busy} disabled={!current || !next || !confirm}>
            Update password
          </Button>
        </div>
      </form>
    </Card>
  );

  return forced ? <div className="flex min-h-screen items-center bg-slate-50 px-4 py-12">{form}</div> : form;
}
