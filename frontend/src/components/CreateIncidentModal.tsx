import { FormEvent, useState } from "react";
import { api, errorMessage } from "../lib/api";
import { SEVERITY_LABEL } from "../lib/format";
import type { Incident, PublicUser, Severity } from "../types";
import { Alert, Button, Field, Modal, inputCls } from "./ui";

const SEVERITIES: Severity[] = ["P1", "P2", "P3", "P4"];
const SLA_HINT: Record<Severity, string> = { P1: "1 hour", P2: "4 hours", P3: "24 hours", P4: "72 hours" };

export default function CreateIncidentModal({
  assignable,
  onClose,
  onCreated,
}: {
  assignable: PublicUser[];
  onClose: () => void;
  onCreated: (incident: Incident) => void;
}) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [severity, setSeverity] = useState<Severity>("P3");
  const [assignee, setAssignee] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const created = await api<Incident>("/incidents", {
        method: "POST",
        body: { title, description, severity, assignee_id: assignee ? Number(assignee) : null },
      });
      onCreated(created);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Modal
      title="New incident"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form="create-incident" loading={busy} disabled={title.trim().length < 3}>
            Create incident
          </Button>
        </>
      }
    >
      <form id="create-incident" onSubmit={submit} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <Field label="Title" htmlFor="new-title">
          <input id="new-title" className={inputCls} value={title} onChange={(e) => setTitle(e.target.value)} minLength={3} maxLength={200} required autoFocus placeholder="e.g. Checkout API returning 500s" />
        </Field>
        <Field label="Description" htmlFor="new-desc">
          <textarea id="new-desc" className={inputCls} rows={4} maxLength={5000} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Impact, symptoms, links…" />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Severity" htmlFor="new-sev" hint={`SLA: resolve within ${SLA_HINT[severity]}`}>
            <select id="new-sev" className={inputCls} value={severity} onChange={(e) => setSeverity(e.target.value as Severity)}>
              {SEVERITIES.map((s) => (
                <option key={s} value={s}>
                  {SEVERITY_LABEL[s]}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Assignee" htmlFor="new-assignee">
            <select id="new-assignee" className={inputCls} value={assignee} onChange={(e) => setAssignee(e.target.value)}>
              <option value="">Unassigned</option>
              {assignable.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </select>
          </Field>
        </div>
      </form>
    </Modal>
  );
}
