import React from "react";
import { Download } from "lucide-react";

export const continuationCase = (id, local) => local && id === "CF-5046197C14";

const states = {
  queued: "Continuation queued",
  running: "Continuation running",
  held: "Continuation on hold",
  failed: "Continuation failed",
  awaiting_proof: "Awaiting final verification",
  completed: "Frozen QC verified",
};

export const continuationLabel = (c) => c && states[c.state];
export const finalEditedResidues = (c) =>
  c?.state === "completed" && c.final_download_url ? c.final_retained_count : null;

export function stage1EventText(c) {
  const events = c?.evidence?.stage1_events;
  return events ? `${events.attempted} attempted · ${events.accepted} accepted · ${events.rejected} rejected` : null;
}

export function progressText(p) {
  if (p?.completed != null && p.total != null) return `${p.completed} / ${p.total} ${p.unit}`;
  if (p?.completed != null) return `${p.completed} ${p.unit} completed`;
  if (p?.total != null) return `${p.total} ${p.unit} total`;
  return null;
}

export function Continuation({ data }) {
  const progress = progressText(data?.progress);
  const evidence = data?.evidence;
  const fscq = evidence?.fscq;
  return (
    <section aria-label="Repair continuation" className="continuation">
      <div className="section-heading"><h2>Repair continuation</h2></div>
      <div className="source-checks" aria-live="polite">
        <span>Current stage<strong>{data?.stage || "Awaiting verified status"}</strong></span>
        {data?.reason && <span>{data.state === "held" ? "Hold reason" : "Publisher note"}<strong>{data.reason}</strong></span>}
        {progress && <span>Progress<strong>{progress}</strong></span>}
        {(evidence?.stage1_events || data?.stage === "phase07_stage1_connectivity") &&
          <span>Stage1 all-gap events (provisional)<strong>{stage1EventText(data) ?? "Not yet verified"}</strong></span>}
        {data && <>
          <span>Original input gate<strong>{evidence?.original_gate_verified ? "Verified (frozen preflight)" : "Not verified"}</strong></span>
          <span>Spatial registration (integer-shift diagnostic)<strong>
            {evidence?.spatial_diagnostic === "no_integer_shift" ? "No integer shift detected" : "Not verified"}
          </strong></span>
          <span>Chain mapping (modeled / construct residues)<strong>
            {evidence?.chains?.map(r => `${r.chain}: ${r.modeled}/${r.construct_length}`).join(" · ") || "Not verified"}
          </strong></span>
          {fscq && <span>FSC-Q invocation<strong>Recorded</strong></span>}
          {fscq && <span>FSC-Q receipt<strong>{fscq.receipt
            ? `Program exit: ${fscq.receipt.program_exit}; usability gate exit: ${fscq.receipt.gate_exit}`
            : "Not yet verified"}</strong></span>}
        </>}
        <span>Final edited residues<strong>{finalEditedResidues(data) ?? "Not yet verified"}</strong></span>
      </div>
      {fscq?.receipt && <details>
        <summary>FSC-Q receipt hashes</summary>
        <p>Summary SHA-256: <code>{fscq.receipt.summary_sha256 ?? "Not recorded"}</code></p>
        <p>Residue table SHA-256: <code>{fscq.receipt.residues_sha256 ?? "Not recorded"}</code></p>
      </details>}
      {data?.state === "completed" && data.final_download_url &&
        <a className="button primary" href={data.final_download_url}>
          <Download size={16} />Download verified final archive
        </a>}
    </section>
  );
}
