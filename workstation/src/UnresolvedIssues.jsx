import React, { useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  Download,
  Focus,
  Info,
  LockKeyhole,
} from "lucide-react";

const region = (r) =>
  `${r.chain}:${r.start}${r.end === r.start ? "" : "\u2013" + r.end}`;
const reason = (value) =>
  ({
    local_fullmap_density_regressed: "Full-map support regressed",
    stage1_connectivity_or_map_gate_rejected:
      "Connectivity / map gate rejected",
    target_geometry_not_improved: "Target geometry not improved",
    target_geometry_resolved_map_halfmap_nonregressed:
      "Target geometry resolved, map non-regressed",
  })[value] || value.replaceAll("_", " ");

export function UnresolvedIssues({
  catalog,
  selected,
  confirmed,
  onConfirm,
  onToggle,
  onFocus,
}) {
  const [stage, setStage] = useState("all"),
    [scope, setScope] = useState("local"),
    [open, setOpen] = useState(null);
  const filtered = catalog.issues.filter(
    (r) =>
      (stage === "all" || r.stage === Number(stage)) &&
      (scope === "local" ? r.local_search_eligible : !r.local_search_eligible),
  );
  return (
    <section className="unresolved-section">
      <div className="section-heading">
        <h2>Unresolved Stage1 / Stage2</h2>
        <a
          className="text-button"
          href={`/cases/${catalog.case}/unresolved.json`}
          download
        >
          <Download size={13} />
          Evidence
        </a>
      </div>
      <div className="unresolved-controls">
        <div className="segmented">
          {[
            ["local", "Local review"],
            ["hold", "Scope holds"],
          ].map(([id, text]) => (
            <button
              key={id}
              className={scope === id ? "active" : ""}
              onClick={() => setScope(id)}
            >
              {text}
              <span>
                {
                  catalog.issues.filter((r) =>
                    id === "local"
                      ? r.local_search_eligible
                      : !r.local_search_eligible,
                  ).length
                }
              </span>
            </button>
          ))}
        </div>
        <select
          aria-label="Unresolved stage filter"
          value={stage}
          onChange={(e) => setStage(e.target.value)}
        >
          <option value="all">Stage1 + Stage2</option>
          <option value="1">Stage1 / connectivity</option>
          <option value="2">Stage2 / backbone</option>
        </select>
        <span className="subtle">
          Final-model hash matched / attempt ledger pending
        </span>
      </div>
      <div className="unresolved-table-wrap">
        <table className="unresolved-table">
          <thead>
            <tr>
              <th>Request</th>
              <th>Stage</th>
              <th>Region</th>
              <th>Problem</th>
              <th>Current evidence</th>
              <th>Previous outcome</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {filtered.map((r) => (
              <React.Fragment key={r.id}>
                <tr className={selected.includes(r.id) ? "requested" : ""}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Request Stage${r.stage} ${region(r)}`}
                      title={
                        r.local_search_eligible
                          ? "Propose for expert-confirmed additional search"
                          : "Outside original local scope; separate scope decision required"
                      }
                      disabled={!r.local_search_eligible}
                      checked={selected.includes(r.id)}
                      onChange={() => onToggle(r.id)}
                    />
                  </td>
                  <td>
                    <span className="issue-stage">S{r.stage}</span>
                  </td>
                  <td>
                    <button
                      className="unresolved-region"
                      onClick={() => onFocus(r)}
                    >
                      {region(r)}
                    </button>
                    {r.missing_keys.length > 0 && (
                      <span className="issue-subline">
                        {r.missing_keys.length} absent / anchors preserved
                      </span>
                    )}
                  </td>
                  <td>
                    {r.kind === "NUMBERING_GAP"
                      ? "Missing coordinates"
                      : r.kind === "BAD_CN_LINK"
                        ? "Backbone discontinuity"
                        : "Ramachandran outlier"}
                    <span
                      className={`issue-subline ${r.recommendation === "scope_hold" ? "hold" : ""}`}
                    >
                      {r.recommendation === "scope_hold" ? (
                        <>
                          <LockKeyhole size={10} />
                          Outside local scope
                        </>
                      ) : r.recommendation === "density_review" ? (
                        "Density confirmation required"
                      ) : (
                        "Review recommended"
                      )}
                    </span>
                  </td>
                  <td>{r.evidence_label}</td>
                  <td>
                    <button
                      className="issue-history-toggle"
                      aria-label={`History Stage${r.stage} ${region(r)}`}
                      aria-expanded={open === r.id}
                      onClick={() => setOpen(open === r.id ? null : r.id)}
                    >
                      {open === r.id ? (
                        <ChevronDown size={12} />
                      ) : (
                        <ChevronRight size={12} />
                      )}
                      <span>
                        {r.failure_reasons.length
                          ? r.failure_reasons.map(reason).join("; ")
                          : "No retained local solution"}
                        <small>
                          {r.history.length} evidence rows / not an attempt
                          count
                        </small>
                      </span>
                    </button>
                  </td>
                  <td>
                    <button
                      className="icon-button"
                      aria-label={`Inspect unresolved Stage${r.stage} ${region(r)}`}
                      title="Inspect region and anchors"
                      onClick={() => onFocus(r)}
                    >
                      <Focus size={16} />
                    </button>
                  </td>
                </tr>
                {open === r.id && (
                  <tr className="issue-history">
                    <td colSpan="7">
                      <div className="history-meta">
                        <strong>Runtime lineage</strong>
                        <span>{catalog.source_run}</span>
                        <span>Budget total: not imported</span>
                      </div>
                      {r.history
                        .filter((h) => h.decision_label)
                        .map((h, i) => (
                          <div className="history-event" key={i}>
                            <code>
                              {h.action_name ||
                                h.selected_action ||
                                "Recorded action"}
                            </code>
                            <span>{h.decision_label}</span>
                            <span>
                              {reason(h.decision_reason || "not recorded")}
                            </span>
                            <small>
                              {h.source_file} / row {h.row}
                            </small>
                            {h.technical_failure_flag === "true" && (
                              <small>
                                Technical flag also present in source
                              </small>
                            )}
                          </div>
                        ))}
                      {r.exclusions.length > 0 && (
                        <div className="history-exclusions">
                          Exclusions: {r.exclusions.map(reason).join("; ")}
                        </div>
                      )}
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
        {!filtered.length && (
          <div className="no-regions">
            No imported unresolved records in this category
          </div>
        )}
      </div>
      <div className="unresolved-confirmation">
        <label>
          <input
            type="checkbox"
            aria-label="Confirm unresolved targets"
            checked={confirmed}
            disabled={!selected.length}
            onChange={(e) => onConfirm(e.target.checked)}
          />
          <span>
            I confirm the selected Stage1/2 targets for additional search.
          </span>
        </label>
        <span>
          {selected.length} issues selected / budget approval still required
        </span>
      </div>
      <div className="validation-provenance">
        <Info size={14} />
        <span>
          Review recommendations, not mandatory edits. Stage2 covers imported
          unsuccessful outcomes only. Missing gaps need density evidence.
          Original scope, QC and cumulative budgets remain in force.
        </span>
      </div>
    </section>
  );
}
