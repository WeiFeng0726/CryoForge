import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  Download,
  FolderOpen,
  Loader2,
  Plus,
  Search,
  X,
} from "lucide-react";
import { fetchJSON, rangeName } from "./workbench-data";
import { continuationCase, continuationLabel, finalEditedResidues, progressText, stage1EventText } from "./Continuation";

export function ExamplesPage({ examples }) {
  return (
    <section className="wb-examples-page">
      <div className="page-heading">
        <div>
          <div className="eyebrow">CRYOFORGE</div>
          <h1>Examples</h1>
          <p>Archived repair results</p>
        </div>
        <a className="button primary" href="#/submit">
          <Plus size={16} />
          Submit repair
        </a>
      </div>
      <div className="wb-example-table">
        <div className="wb-example-table-head">
          <span>Structure</span>
          <span>Experimental density</span>
          <span>Retained changes</span>
          <span />
        </div>
        {examples.map((item) => (
          <a
            key={item.id}
            href={`#/examples/${item.id}`}
            className="wb-example-row"
          >
            <span>
              <strong>
                {item.id} <b>{item.name}</b>
              </strong>
              <small>{item.description}</small>
            </span>
            <span>
              {item.emd}
              <small>{item.resolution.toFixed(2)} Å</small>
            </span>
            <span>
              {item.regions.length} regions
              <small>{item.edited_residues} residues</small>
            </span>
            <span className="wb-inline-command">
              View result
              <ArrowRight size={15} />
            </span>
          </a>
        ))}
      </div>
    </section>
  );
}

const status = {
  local_running: "Running locally",
  local_queued: "Queued locally",
  technical_hold: "Technical hold",
  awaiting_worker: "Awaiting compute",
  cancelled: "Cancelled",
  completed: "Completed",
  awaiting_review: "Awaiting review",
  running: "Running",
  failed: "Failed",
};
export function TaskWorkspace({ jobs, reviewTab = false, navigate, local }) {
  const [requests, setRequests] = useState([]),
    [selectedTab, setSelectedTab] = useState(reviewTab ? "reviews" : "jobs"),
    [query, setQuery] = useState(""),
    [opened, setOpened] = useState(null),
    [error, setError] = useState("");
  useEffect(() => {
    fetchJSON("/api/review-requests")
      .then(setRequests)
      .catch((e) => setError(e.message));
  }, []);
  const records = (selectedTab === "jobs" ? jobs : requests).filter((r) =>
    `${r.name} ${r.id} ${r.case || ""}`
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  return (
    <section className="wb-tasks-page">
      <div className="page-heading">
        <div>
          <div className="eyebrow">CRYOFORGE</div>
          <h1>My tasks</h1>
          <p>{local ? "Local workstation tasks" : "Local tasks · Worker disconnected"}</p>
        </div>
        <a className="button primary" href="#/submit">
          <Plus size={16} />
          Submit repair
        </a>
      </div>
      <div className="wb-task-filters">
        <div
          className="wb-result-tabs"
          role="tablist"
          aria-label="Task category"
        >
          {[
            ["jobs", "Repair tasks", jobs.length],
            ["reviews", "Follow-up requests", requests.length],
          ].map(([id, title, count]) => (
            <button
              key={id}
              className={selectedTab === id ? "active" : ""}
              aria-selected={selectedTab === id}
              role="tab"
              onClick={() => {
                setSelectedTab(id);
                setOpened(null);
              }}
            >
              {title}
              <b>{count}</b>
            </button>
          ))}
        </div>
        <div className="wb-search">
          <Search size={14} />
          <input
            aria-label="Search tasks"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Task name or ID"
          />
        </div>
      </div>
      {error && <div className="error-banner">{error}</div>}
      <div className="wb-task-table">
        <div className="wb-task-table-head">
          <span>Task</span>
          <span>Status</span>
          <span>Created</span>
          <span />
        </div>
        {records.map((r) => {
          const c = selectedTab === "jobs" && continuationCase(r.id, local) ? r.continuation : null;
          const progress = progressText(c?.progress);
          const edited = finalEditedResidues(c);
          const events = stage1EventText(c);
          return <React.Fragment key={r.id}>
            <button
              className="wb-task-row"
              onClick={() =>
                selectedTab === "jobs"
                  ? navigate(`/job/${r.id}`)
                  : setOpened(opened === r.id ? null : r.id)
              }
            >
              <span>
                <strong>
                  {selectedTab === "jobs"
                    ? r.name
                    : `${r.case} · Local repair request`}
                </strong>
                <small>
                  {r.id}
                  {selectedTab === "jobs"
                    ? ` · ${r.input_mode === "build_from_map" ? "Build + repair" : "Existing model"}`
                    : ""}
                  {selectedTab === "reviews"
                    ? ` · ${r.residue_count} target residues`
                    : ""}
                  {c && ` · ${c.stage}`}
                  {progress && ` · ${progress}`}
                  {events && ` · Stage1 all-gap events (provisional): ${events}`}
                  {edited != null && ` · Final edited residues: ${edited}`}
                </small>
              </span>
              <span
                className={`wb-task-status ${c?.state === "completed" ? "verified" : r.status === "cancelled" ? "neutral" : "pending"}`}
              >
                {continuationLabel(c) || status[r.status] || r.status}
              </span>
              <time>
                {new Date(r.created_at).toLocaleString("en-GB", {
                  month: "2-digit",
                  day: "2-digit",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </time>
              <span className="wb-inline-command">
                View
                <ArrowRight size={14} />
              </span>
            </button>
            {opened === r.id && (
              <div className="wb-request-detail">
                <div className="wb-section-title">
                  <h2>Local repair request</h2>
                  <a
                    className="button secondary"
                    href={`/api/review-requests/${r.id}/archive`}
                  >
                    <Download size={14} />
                    Download request bundle
                  </a>
                </div>
                <dl>
                  <div>
                    <dt>Status</dt>
                    <dd>Awaiting review; no repair dispatched</dd>
                  </div>
                  <div>
                    <dt>Target residues</dt>
                    <dd>
                      {r.residue_keys.join(", ") || "No modeled targets"}
                      {r.missing_residue_keys?.length
                        ? `; missing: ${r.missing_residue_keys.join(", ")}`
                        : ""}
                    </dd>
                  </div>
                  {r.anchor_residue_keys?.length > 0 && (
                    <div>
                      <dt>Protected anchors</dt>
                      <dd>{r.anchor_residue_keys.join(", ")}</dd>
                    </div>
                  )}
                  <div>
                    <dt>QC</dt>
                    <dd>Original protocol; QC unchanged</dd>
                  </div>
                  <div>
                    <dt>Note</dt>
                    <dd>{r.note || "None"}</dd>
                  </div>
                </dl>
                <details>
                  <summary>Source and budget</summary>
                  <p>
                    Additional attempts requested: {r.requested_attempts} ; not
                    authorized. Historical budget reconciliation required.
                  </p>
                  <code>{r.source_model_sha256}</code>
                  <ul>
                    {r.dispatch_blockers.map((b) => (
                      <li key={b}>{b}</li>
                    ))}
                  </ul>
                </details>
              </div>
            )}
          </React.Fragment>;
        })}
        {!records.length && (
          <div className="empty-state">
            <FolderOpen size={28} />
            <h3>{query ? "No matching tasks" : "No tasks yet"}</h3>
            <a className="button secondary" href="#/submit">
              <Plus size={15} />
              Submit repair
            </a>
          </div>
        )}
      </div>
    </section>
  );
}
