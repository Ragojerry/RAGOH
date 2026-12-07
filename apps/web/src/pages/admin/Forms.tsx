/** Forms: upload an XLSForm, check it and preview the questions before publishing,
 * see version history, download the original, switch a form off. */
import { useEffect, useState } from "react";
import { download, errorMessage, get, patch, upload } from "../../lib/api";
import { useData } from "../../lib/hooks";
import { Panel, useCampaigns } from "./common";

interface Version {
  form_id: string;
  version_id: string;
  version: string;
  published_at: string;
  schema?: FormSchema | null;
}
interface FormRow {
  form_id: string;
  campaign_id: string;
  id_string: string;
  name: string;
  kind: "survey" | "supervision" | "backcheck";
  is_active: boolean;
  versions: Version[];
}
interface Field {
  type: string;
  name: string;
  label?: string;
  hint?: string;
  required?: string;
  relevant?: string;
  constraint?: string;
  calculation?: string;
  choices?: { name: string; label: string }[];
  children?: Field[];
}
interface FormSchema {
  id_string: string;
  version: string;
  title: string;
  fields: Field[];
}
interface Check {
  ok: boolean;
  error: string | null;
  id_string: string | null;
  version: string | null;
  title: string | null;
  exists: boolean;
  version_exists: boolean;
  schema: FormSchema | null;
}

const KIND_TEXT = {
  survey: ["Survey", "Filled by collectors at visit points."],
  supervision: ["Supervision checklist", "Filled by supervisors when they observe a collector."],
  backcheck: ["Back-check", "Re-asks a few questions at a visited household to confirm the visit."],
} as const;

export function FormsTab() {
  const campaigns = useCampaigns();
  const [campaignId, setCampaignId] = useState("");
  useEffect(() => {
    if (!campaignId && campaigns.data?.[0]) setCampaignId(campaigns.data[0].id);
  }, [campaigns.data, campaignId]);
  const forms = useData(() => (campaignId ? get<FormRow[]>("/forms/all", { campaign_id: campaignId }) : Promise.resolve([])), [campaignId]);
  const [uploading, setUploading] = useState(false);
  const [preview, setPreview] = useState<{ title: string; schema: FormSchema } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const showVersion = async (f: FormRow, v: Version) => {
    setError(null);
    try {
      const full = await get<Version>(`/forms/versions/${v.version_id}`);
      if (full.schema) setPreview({ title: `${f.name} · version ${v.version}`, schema: full.schema });
    } catch (e) {
      setError(errorMessage(e));
    }
  };
  const toggle = async (f: FormRow) => {
    setError(null);
    try {
      await patch(`/forms/${f.form_id}`, { is_active: !f.is_active });
      forms.reload();
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  return (
    <>
      <div className="filters">
        {(campaigns.data?.length ?? 0) > 1 && (
          <label>
            Project
            <select value={campaignId} onChange={(e) => setCampaignId(e.target.value)}>
              {(campaigns.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
        )}
        <span style={{ flex: 1 }} />
        <button disabled={!campaignId} onClick={() => setUploading(true)}>+ Upload form</button>
      </div>
      <div className="muted small">Forms are made in Excel as an <b>XLSForm</b> (the same format as KoboToolbox and ODK). To change a form, edit the spreadsheet, raise the <code>version</code> in its settings sheet and upload it again. Phones get the newest version at their next sync; surveys already filled keep the version they were made with.</div>
      {(error || forms.error) && <div className="error">{error ?? forms.error}</div>}
      <div className="card" style={{ padding: 0 }}>
        <table className="data">
          <thead><tr><th>Form</th><th>Type</th><th>Current version</th><th>History</th><th>Status</th><th /></tr></thead>
          <tbody>
            {(forms.data ?? []).map((f) => {
              const latest = f.versions[0];
              return (
                <tr key={f.form_id} className={f.is_active ? "" : "muted"}>
                  <td><b>{f.name}</b><div className="small muted">{f.id_string}</div></td>
                  <td>{KIND_TEXT[f.kind][0]}</td>
                  <td>
                    {latest ? <>v{latest.version}<div className="small muted">{new Date(latest.published_at).toLocaleDateString()}</div></> : "—"}
                  </td>
                  <td className="small">
                    {f.versions.map((v) => (
                      <div key={v.version_id}>
                        <a href="#" onClick={(e) => { e.preventDefault(); showVersion(f, v); }}>v{v.version}</a>{" "}
                        <a href="#" className="muted" onClick={(e) => { e.preventDefault(); download(`/forms/versions/${v.version_id}/xlsform`, {}).catch((err) => setError(errorMessage(err))); }}>.xlsx</a>
                      </div>
                    ))}
                  </td>
                  <td><span className={`chip ${f.is_active ? "" : "sev-low"}`}>{f.is_active ? "On phones" : "Switched off"}</span></td>
                  <td className="right"><button className="secondary" onClick={() => toggle(f)}>{f.is_active ? "Switch off" : "Switch on"}</button></td>
                </tr>
              );
            })}
            {forms.data && !forms.data.length && <tr><td colSpan={6} className="muted">No forms in this project yet. Upload an XLSForm to start.</td></tr>}
          </tbody>
        </table>
      </div>
      {uploading && <UploadPanel campaignId={campaignId} onClose={() => setUploading(false)} onPublished={() => forms.reload()} />}
      {preview && (
        <Panel title={preview.title} onClose={() => setPreview(null)}>
          <FormPreview schema={preview.schema} />
        </Panel>
      )}
    </>
  );
}

function UploadPanel({ campaignId, onClose, onPublished }: { campaignId: string; onClose: () => void; onPublished: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [kind, setKind] = useState<FormRow["kind"]>("survey");
  const [check, setCheck] = useState<Check | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const runCheck = async (f: File) => {
    setBusy(true);
    setError(null);
    setDone(null);
    setCheck(null);
    try {
      setCheck(await upload<Check>("/forms/check", f, { campaign_id: campaignId }));
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const publish = async () => {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const v = await upload<Version>("/forms", file, { campaign_id: campaignId, kind });
      setDone(`Published version ${v.version}. Phones will get it at their next sync.`);
      onPublished();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel title="Upload a form" onClose={onClose}>
      <div className="form">
        <label>
          What is this form for?
          <select value={kind} onChange={(e) => setKind(e.target.value as FormRow["kind"])}>
            {(Object.keys(KIND_TEXT) as FormRow["kind"][]).map((k) => <option key={k} value={k}>{KIND_TEXT[k][0]}</option>)}
          </select>
          <span className="small muted">{KIND_TEXT[kind][1]}</span>
        </label>
        <label>
          XLSForm file (.xlsx)
          <input
            type="file" accept=".xlsx"
            onChange={(e) => { const f = e.target.files?.[0] ?? null; setFile(f); if (f) runCheck(f); }}
          />
        </label>
        {busy && <div className="small muted">Working…</div>}
        {error && <div className="error">{error}</div>}
        {check && !check.ok && <div className="card error" style={{ whiteSpace: "pre-wrap" }}>{check.error}</div>}
        {check?.ok && (
          <div className="card notice small">
            <b>{check.title}</b> · form id <code>{check.id_string}</code> · version <b>{check.version}</b><br />
            {check.version_exists
              ? "This exact version is already published — nothing will change."
              : check.exists
                ? "A new version of an existing form. Phones will switch to it at their next sync."
                : "A new form for this project."}
          </div>
        )}
        {done && <div className="card notice">{done}</div>}
        {check?.ok && !done && !check.version_exists && (
          <div><button disabled={busy} onClick={publish}>Publish to phones</button></div>
        )}
        {check?.schema && <FormPreview schema={check.schema} />}
      </div>
    </Panel>
  );
}

const TYPE_TEXT: Record<string, string> = {
  text: "Text", integer: "Whole number", decimal: "Number", select_one: "Choose one", select_multiple: "Choose any",
  date: "Date", time: "Time", datetime: "Date & time", geopoint: "GPS point", image: "Photo", photo: "Photo",
  signature: "Signature", barcode: "Barcode / QR", note: "Note", calculate: "Calculated", group: "Group", repeat: "Repeat",
};

/** Read-only list of the questions, with skip logic and choices, for checking a form. */
export function FormPreview({ schema }: { schema: FormSchema }) {
  const count = (fs: Field[]): number => fs.reduce((n, f) => n + (f.children ? count(f.children) : f.type === "calculate" ? 0 : 1), 0);
  return (
    <div className="form-preview">
      <div className="small muted">{count(schema.fields)} questions</div>
      <FieldList fields={schema.fields} />
    </div>
  );
}

function FieldList({ fields }: { fields: Field[] }) {
  return (
    <ol>
      {fields.map((f) => (
        <li key={f.name} className={f.type === "group" || f.type === "repeat" ? "group" : ""}>
          <div>
            <b>{f.label ?? f.name}</b>{" "}
            <span className="chip">{TYPE_TEXT[f.type] ?? f.type}</span>
            {f.required && f.required !== "false()" && f.required !== "no" && <span className="chip sev-medium">required</span>}
          </div>
          {f.hint && <div className="small muted">{f.hint}</div>}
          {f.relevant && <div className="small muted">Shown only if <code>{f.relevant}</code></div>}
          {f.constraint && <div className="small muted">Must satisfy <code>{f.constraint}</code></div>}
          {f.calculation && <div className="small muted">= <code>{f.calculation}</code></div>}
          {f.choices && <div className="small">{f.choices.map((c) => c.label).join(" · ")}</div>}
          {f.children && <FieldList fields={f.children} />}
        </li>
      ))}
    </ol>
  );
}
