import { FormEvent, useCallback, useEffect, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { RoleBadge, ToneBadge } from "../components/badges";
import { IconKey, IconPlus } from "../components/icons";
import { Alert, Button, Card, EmptyState, Field, Modal, Spinner, inputCls } from "../components/ui";
import { useToast } from "../components/toast";
import { api, errorMessage } from "../lib/api";
import { randomPassword, timeAgo } from "../lib/format";
import type { AdminUser, Role } from "../types";

const ROLES: Role[] = ["admin", "engineer", "viewer"];
const ROLE_HELP: Record<Role, string> = {
  admin: "Full access, including user management",
  engineer: "Create, assign and resolve incidents",
  viewer: "Read-only access to incidents and dashboard",
};

function PasswordField({ id, value, onChange }: { id: string; value: string; onChange: (v: string) => void }) {
  return (
    <Field label="Temporary password" htmlFor={id} hint="Share it securely. The user must choose their own password at first sign-in.">
      <div className="flex gap-2">
        <input id={id} className={inputCls} value={value} onChange={(e) => onChange(e.target.value)} autoComplete="off" minLength={12} required spellCheck={false} />
        <Button variant="secondary" onClick={() => onChange(randomPassword())}>
          Generate
        </Button>
      </div>
    </Field>
  );
}

function UserModal({ onClose, onSaved }: { onClose: () => void; onSaved: (u: AdminUser) => void }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<Role>("engineer");
  const [password, setPassword] = useState(() => randomPassword());
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onSaved(await api<AdminUser>("/admin/users", { method: "POST", body: { name, email, role, password } }));
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Modal
      title="Add user"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form="add-user" loading={busy} disabled={!name || !email || password.length < 12}>
            Create user
          </Button>
        </>
      }
    >
      <form id="add-user" onSubmit={submit} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <Field label="Full name" htmlFor="u-name">
          <input id="u-name" className={inputCls} value={name} onChange={(e) => setName(e.target.value)} maxLength={100} required autoFocus />
        </Field>
        <Field label="Email" htmlFor="u-email">
          <input id="u-email" type="email" className={inputCls} value={email} onChange={(e) => setEmail(e.target.value)} required />
        </Field>
        <Field label="Role" htmlFor="u-role" hint={ROLE_HELP[role]}>
          <select id="u-role" className={inputCls} value={role} onChange={(e) => setRole(e.target.value as Role)}>
            {ROLES.map((r) => (
              <option key={r} value={r} className="capitalize">
                {r}
              </option>
            ))}
          </select>
        </Field>
        <PasswordField id="u-pass" value={password} onChange={setPassword} />
      </form>
    </Modal>
  );
}

function ResetModal({ user, onClose, onDone }: { user: AdminUser; onClose: () => void; onDone: (u: AdminUser) => void }) {
  const [password, setPassword] = useState(() => randomPassword());
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onDone(await api<AdminUser>(`/admin/users/${user.id}/reset-password`, { method: "POST", body: { password } }));
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Modal
      title={`Reset password · ${user.name}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form="reset-pass" loading={busy} disabled={password.length < 12}>
            Reset password
          </Button>
        </>
      }
    >
      <form id="reset-pass" onSubmit={submit} className="space-y-4">
        <Alert tone="info">This signs the user out everywhere, clears any lockout and requires a new password at next sign-in.</Alert>
        {error && <Alert>{error}</Alert>}
        <PasswordField id="r-pass" value={password} onChange={setPassword} />
      </form>
    </Modal>
  );
}

function statusOf(u: AdminUser): { tone: "ok" | "warn" | "bad" | "muted"; label: string } {
  if (!u.is_active) return { tone: "muted", label: "Deactivated" };
  if (u.locked) return { tone: "bad", label: "Locked" };
  if (!u.has_password) return { tone: "warn", label: "No password set" };
  if (u.must_change_password) return { tone: "warn", label: "Password change pending" };
  return { tone: "ok", label: "Active" };
}

export default function UsersPage() {
  const { user: me } = useAuth();
  const toast = useToast();
  const [users, setUsers] = useState<AdminUser[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [resetting, setResetting] = useState<AdminUser | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(async () => {
    try {
      setUsers(await api<AdminUser[]>("/admin/users"));
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);
  useEffect(() => void load(), [load]);

  const replace = (u: AdminUser) => setUsers((list) => (list ? list.map((x) => (x.id === u.id ? u : x)) : list));

  async function act(u: AdminUser, fn: () => Promise<AdminUser>, success: string) {
    setBusyId(u.id);
    try {
      replace(await fn());
      toast.success(success);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusyId(null);
    }
  }

  const patch = (u: AdminUser, body: Record<string, unknown>, success: string) =>
    act(u, () => api<AdminUser>(`/admin/users/${u.id}`, { method: "PATCH", body }), success);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Users</h1>
          <p className="text-sm text-slate-500">Manage who can access the tracker and what they can do.</p>
        </div>
        <Button onClick={() => setAdding(true)}>
          <IconPlus className="h-4 w-4" /> Add user
        </Button>
      </div>

      {error && <Alert>{error}</Alert>}

      <Card className="overflow-hidden">
        {!users && !error && (
          <div className="flex justify-center py-16 text-slate-400">
            <Spinner className="h-6 w-6" />
          </div>
        )}
        {users && users.length === 0 && <EmptyState title="No users" />}
        {users && users.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Last sign-in</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => {
                  const st = statusOf(u);
                  const self = u.id === me?.id;
                  const busy = busyId === u.id;
                  return (
                    <tr key={u.id}>
                      <td className="px-4 py-3">
                        <p className="font-medium text-slate-900">
                          {u.name} {self && <span className="text-xs font-normal text-slate-400">(you)</span>}
                        </p>
                        <p className="text-xs text-slate-500">{u.email}</p>
                      </td>
                      <td className="px-4 py-3">
                        {self ? (
                          <RoleBadge role={u.role} />
                        ) : (
                          <select
                            aria-label={`Role for ${u.name}`}
                            className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-sm capitalize"
                            value={u.role}
                            disabled={busy}
                            onChange={(e) => void patch(u, { role: e.target.value }, `${u.name} is now ${e.target.value}`)}
                          >
                            {ROLES.map((r) => (
                              <option key={r} value={r}>
                                {r}
                              </option>
                            ))}
                          </select>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <ToneBadge tone={st.tone}>{st.label}</ToneBadge>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-slate-500">{timeAgo(u.last_login_at)}</td>
                      <td className="px-4 py-3">
                        <div className="flex justify-end gap-2">
                          {u.locked && (
                            <Button size="sm" variant="secondary" disabled={busy} onClick={() => void act(u, () => api<AdminUser>(`/admin/users/${u.id}/unlock`, { method: "POST" }), "Account unlocked")}>
                              Unlock
                            </Button>
                          )}
                          <Button size="sm" variant="secondary" disabled={busy} onClick={() => setResetting(u)}>
                            <IconKey className="h-3.5 w-3.5" /> Reset password
                          </Button>
                          {!self && (
                            <Button
                              size="sm"
                              variant={u.is_active ? "danger" : "secondary"}
                              disabled={busy}
                              onClick={() => void patch(u, { is_active: !u.is_active }, u.is_active ? `${u.name} deactivated` : `${u.name} reactivated`)}
                            >
                              {u.is_active ? "Deactivate" : "Reactivate"}
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {adding && (
        <UserModal
          onClose={() => setAdding(false)}
          onSaved={(u) => {
            setAdding(false);
            setUsers((l) => (l ? [...l, u].sort((a, b) => a.name.localeCompare(b.name)) : l));
            toast.success(`${u.name} added. They must change the temporary password at first sign-in.`);
          }}
        />
      )}
      {resetting && (
        <ResetModal
          user={resetting}
          onClose={() => setResetting(null)}
          onDone={(u) => {
            replace(u);
            setResetting(null);
            toast.success(`Password reset for ${u.name}`);
          }}
        />
      )}
    </div>
  );
}
