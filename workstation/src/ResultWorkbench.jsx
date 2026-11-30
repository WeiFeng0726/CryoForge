import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  ArrowDownToLine,
  ArrowRight,
  BarChart3,
  Box,
  Camera,
  Check,
  CheckCircle2,
  ChevronDown,
  Download,
  FileText,
  Focus,
  Info,
  Layers,
  ListChecks,
  Loader2,
  LockKeyhole,
  Maximize2,
  Minimize2,
  MousePointer2,
  Plus,
  RotateCcw,
  Ruler,
  Search,
  Send,
  Settings2,
  ShieldCheck,
  SquareMousePointer,
  X,
} from "lucide-react";
import { MetricDistributions } from "./MetricDistributions";
import { StructureLocator, residueMetric } from "./StructureLocator";
import {
  countLabel,
  fetchJSON,
  format,
  issueGroup,
  issueType,
  metricInfo,
  metricScope,
  rangeName,
  reasonLabel,
  residueName,
} from "./workbench-data";

function ToolButton({ icon: Icon, label, active, ...props }) {
  return (
    <button
      className={`wb-tool-button ${active ? "active" : ""}`}
      aria-label={label}
      title={label}
      aria-pressed={active}
      {...props}
    >
      <Icon size={17} />
    </button>
  );
}

function SummaryMetrics({ metrics, onOpen }) {
  return (
    <section className="wb-metrics" aria-label="Before / After metrics">
      <div className="wb-section-title">
        <h2>Before / After metrics</h2>
        <button className="wb-inline-command" onClick={() => onOpen("qscore")}>
          <BarChart3 size={15} />
          Metric distributions
        </button>
      </div>
      <div className="wb-metric-grid" style={{ "--metrics": metrics.length }}>
        {metrics.map((m) => {
          const config = metricInfo[m.key],
            delta =
              Number.isFinite(m.final) && Number.isFinite(m.initial)
                ? m.final - m.initial
                : null;
          const improved =
            delta != null && (m.higher_better ? delta > 0 : delta < 0);
          return (
            <button
              className="wb-summary-metric"
              key={m.key}
              onClick={() => onOpen(m.key)}
              title={`View ${config.name} scores or distribution`}
            >
              <span className="wb-metric-title">
                {config.name}
                <span>
                  {m.higher_better ? "↑ Higher is better" : "↓ Lower is better"}
                </span>
              </span>
              <span className="wb-metric-pair">
                <span>
                  {format(m.initial, config.digits)}
                  {m.unit === "%" ? "%" : ""}
                </span>
                <ArrowRight size={14} />
                <strong>
                  {format(m.final, config.digits)}
                  {m.unit === "%" ? "%" : ""}
                </strong>
              </span>
              <span className="wb-metric-bottom">
                <b
                  className={
                    improved
                      ? "wb-good"
                      : delta == null || delta === 0
                        ? ""
                        : "wb-bad"
                  }
                >
                  {delta > 0 ? "+" : ""}
                  {format(delta, config.digits)}
                </b>
                <span>{metricScope(m)}</span>
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

function PendingPanel({ catalog, selected, focused, onFocus, onToggle }) {
  const [group, setGroup] = useState("recommended"),
    [stage, setStage] = useState("all"),
    [query, setQuery] = useState("");
  const counts = Object.fromEntries(
    ["recommended", "density", "hold"].map((g) => [
      g,
      catalog.issues.filter((r) => issueGroup(r) === g).length,
    ]),
  );
  const filtered = catalog.issues.filter(
    (r) =>
      issueGroup(r) === group &&
      (stage === "all" || r.stage === Number(stage)) &&
      `${r.chain}:${r.start}-${r.end}`.includes(query),
  );
  if (catalog.import_status === "not_imported")
    return (
      <section className="wb-region-panel">
        <h2>Unresolved regions</h2>
        <p>{catalog.coverage_note}</p>
        <p>Existing coordinates and validation records remain available for manual review.</p>
      </section>
    );
  return (
    <section className="wb-region-panel wb-pending-panel">
      <div className="wb-section-title">
        <h2>Unresolved regions</h2>
        <a
          className="wb-inline-command"
          href={`/cases/${catalog.case}/unresolved.json`}
          download
          title="Download source evidence"
        >
          <ArrowDownToLine size={15} />
        </a>
      </div>
      <div className="wb-issue-categories" aria-label="Issue category">
        {[
          ["recommended", "Recommended"],
          ["density", "Density review"],
          ["hold", "Scope holds"],
        ].map(([id, title]) => (
          <button
            key={id}
            className={group === id ? "active" : ""}
            onClick={() => setGroup(id)}
          >
            {title}
            <b>{counts[id]}</b>
          </button>
        ))}
      </div>
      <div className="wb-region-filters">
        <select
          aria-label="Issue stage"
          value={stage}
          onChange={(e) => setStage(e.target.value)}
        >
          <option value="all">All Stage1 / Stage2</option>
          <option value="1">Stage1 · Connectivity / gaps</option>
          <option value="2">Stage2 · Backbone geometry</option>
        </select>
        <div className="wb-search">
          <Search size={14} />
          <input
            aria-label="Search unresolved regions"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Chain or residue number"
          />
        </div>
      </div>
      <div className="wb-pending-list">
        {filtered.map((r) => (
          <article
            key={r.id}
            className={`wb-issue-row ${focused?.id === r.id ? "focused" : ""} ${selected.includes(r.id) ? "selected" : ""}`}
          >
            <div className="wb-issue-first">
              <input
                type="checkbox"
                aria-label={`Select unresolved ${rangeName(r)}`}
                title={
                  r.local_search_eligible
                    ? "Add to follow-up request"
                    : "Outside the original local scope"
                }
                disabled={!r.local_search_eligible}
                checked={selected.includes(r.id)}
                onChange={() => onToggle(r.id)}
              />
              <button className="wb-region-name" onClick={() => onFocus(r)}>
                {rangeName(r)}
              </button>
              <span className="wb-stage-label">Stage{r.stage}</span>
              <button
                className="wb-inline-command"
                aria-label={`Locate unresolved ${rangeName(r)}`}
                onClick={() => onFocus(r)}
              >
                <Focus size={13} />
                Locate
              </button>
            </div>
            <div className="wb-issue-detail">
              <strong>{issueType(r)}</strong>
              <span>
                {r.kind === "NUMBERING_GAP"
                  ? `${r.missing_keys.length} residues missing; both anchors protected`
                  : r.stage === 2
                    ? r.evidence_label.replace(
                        /(\d+) final Ramachandran outlier residues/,
                        (_, n) =>
                          `${n} final Ramachandran outlier${Number(n) === 1 ? "" : "s"}`,
                      )
                    : `Current C–N distance ${format(r.current_cn_A)} Å`}
              </span>
            </div>
            <div className="wb-issue-reason">
              {r.recommendation === "scope_hold" ? (
                <>
                  <LockKeyhole size={11} />
                  Outside original scope; direct follow-up disabled
                </>
              ) : r.failure_reasons.length ? (
                reasonLabel(r.failure_reasons[0])
              ) : r.history_status === "not_recorded" ? (
                "Final-validation finding; attempt history not recorded"
              ) : (
                "Density support must be reviewed before rebuilding"
              )}
            </div>
          </article>
        ))}
        {!filtered.length && (
          <div className="wb-no-data">
            No imported Stage1/2 unresolved records in this category
          </div>
        )}
      </div>
      <div className="wb-panel-note">
        {group === "density"
          ? "Missing coordinates require density and anchor review."
          : group === "hold"
            ? "Selection does not unlock scope holds or relax QC."
            : catalog.import_status === "imported"
              ? "Stage2: final Ramachandran outliers. Missing history is not zero attempts."
              : "Final-endpoint evidence only. Stage2 covers imported failed trajectories."}
      </div>
      {focused && (
        <details className="wb-lineage">
          <summary>
            <FileText size={13} />
            History and QC evidence
          </summary>
          <div className="wb-lineage-body">
            {focused.final_validation_records?.map((record) => (
              <div key={record.key}>
                <strong>{record.key} · Ramachandran outlier</strong>
                <span>φ {format(record.phi,1)}° · ψ {format(record.psi,1)}°</span>
                <small>{record.source_file} · Row {record.row}</small>
              </div>
            ))}
            <p>
              {focused.history.length} evidence records; not an attempt count.
            </p>
            {focused.history
              .filter((r) => r.decision_label)
              .map((r, i) => (
                <div key={i}>
                  <code>{r.action_name || r.selected_action}</code>
                  <span>{reasonLabel(r.decision_reason)}</span>
                  <small>
                    {r.source_file} · Row {r.row}
                  </small>
                  {r.technical_failure_flag === "true" && (
                    <small>
                      Original record also flags a technical failure
                    </small>
                  )}
                </div>
              ))}
            <p>
              Historical budget reconciliation required. Original QC unchanged.
            </p>
          </div>
        </details>
      )}
    </section>
  );
}

function RetainedPanel({ data, selected, onFocus }) {
  const [query, setQuery] = useState("");
  const filtered = data.regions.filter((r) => rangeName(r).includes(query));
  return (
    <section className="wb-region-panel">
      <div className="wb-section-title">
        <h2>
          {data.comparison ? "Candidate changes" : "Retained changes"} <span>{data.regions.length}</span>
        </h2>
      </div>
      <div className="wb-search wb-retained-search">
        <Search size={14} />
        <input
          aria-label="Search retained changes"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Chain or residue number"
        />
      </div>
      <div className="wb-retained-columns">
        <span>Region</span>
        <span>Region Q-score</span>
      </div>
      <div className="wb-retained-list">
        {filtered.map((r) => (
          <button
            key={r.id}
            className={`wb-retained-row ${selected?.id === r.id ? "focused" : ""}`}
            aria-label={`Locate retained ${rangeName(r)}`}
            onClick={() => onFocus(r)}
          >
            <span>
              <strong>{rangeName(r)}</strong>
              <small>
                {data.comparison ? "Coordinate displacement" : r.kind === "completion"
                  ? "Added coordinates"
                  : r.kind === "backbone"
                    ? "Backbone adjustment"
                    : "Side-chain adjustment"}{" "}
                · {countLabel(r.count, "residue")}
              </small>
            </span>
            <span className="wb-retained-q">
              {format(r.q_initial, 2)}
              <ArrowRight size={11} />
              <b
                className={
                  r.q_initial != null && r.q_final < r.q_initial ? "wb-bad" : ""
                }
              >
                {format(r.q_final, 2)}
              </b>
              <small>
                {r.paired_n
                  ? countLabel(r.paired_n, "paired residue")
                  : "No paired initial value"}
              </small>
            </span>
            <Focus size={14} />
          </button>
        ))}
        {!filtered.length && (
          <div className="wb-no-data">No matching retained regions</div>
        )}
      </div>
      <div className="wb-panel-note">
        Final coordinate-change windows, not action counts.
      </div>
    </section>
  );
}

function RequestDialog({
  data,
  catalog,
  issues,
  manual,
  onClose,
  onSaved,
  viewer,
}) {
  const dialog = useRef(null),
    token = useRef(crypto.randomUUID());
  const [confirmed, setConfirmed] = useState(false),
    [note, setNote] = useState(""),
    [attempts, setAttempts] = useState(8),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  useEffect(() => {
    dialog.current.showModal();
  }, []);
  const targets = new Set([
    ...manual.map((r) => r.key),
    ...issues.flatMap((r) =>
      r.kind === "NUMBERING_GAP" ? r.missing_keys : r.present_keys,
    ),
  ]);
  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    const camera = viewer.current?.snapshot();
    try {
      const result = await fetchJSON("/api/review-requests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          case: data.id,
          source_model_sha256: data.source.model_sha256.final,
          residue_keys: manual.map((r) => r.key),
          unresolved_issue_ids: issues.map((r) => r.id),
          unresolved_catalog_id: issues.length ? catalog.catalog_id : null,
          unresolved_confirmation: confirmed,
          note,
          requested_attempts: attempts,
          client_key: token.current,
          camera: camera
            ? {
                position: [...camera.position],
                target: [...camera.target],
                up: [...camera.up],
              }
            : null,
        }),
      });
      onSaved(result);
      onClose();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <dialog
      ref={dialog}
      className="wb-request-dialog"
      aria-label="Confirm local follow-up"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
    >
      <form onSubmit={submit}>
        <div className="wb-dialog-heading">
          <div>
            <h2>Confirm local follow-up</h2>
            <span>{data.id} · Current Post-QC model</span>
          </div>
          <ToolButton
            icon={X}
            label="Close request"
            disabled={busy}
            onClick={onClose}
            type="button"
          />
        </div>
        <div className="wb-request-targets">
          <h3>
            {countLabel(issues.length, "region")},{" "}
            {countLabel(targets.size, "target residue")}
          </h3>
          {issues.map((r) => (
            <div key={r.id}>
              <strong>{rangeName(r)}</strong>
              <span>
                Stage{r.stage} · {issueType(r)}
              </span>
              {r.missing_keys.length > 0 && (
                <small>
                  Gap targets: {r.missing_keys.join(", ")}; both anchors
                  protected
                </small>
              )}
            </div>
          ))}
          {manual.length > 0 && (
            <div>
              <strong>Custom residues</strong>
              <span>{manual.map(residueName).join(", ")}</span>
            </div>
          )}
        </div>
        <div className="wb-request-policy">
          <ShieldCheck size={16} />
          <span>
            Original QC · Inherited attempts · Local search request only
          </span>
        </div>
        <label className="wb-note-label">
          Note (optional)
          <textarea
            aria-label="Follow-up note"
            rows="3"
            maxLength="5000"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </label>
        <details className="wb-request-advanced">
          <summary>Advanced: budget and source version</summary>
          <label>
            Requested additional attempts
            <input
              aria-label="Requested additional attempts"
              type="number"
              min="1"
              max="20"
              step="1"
              value={attempts}
              onChange={(e) => setAttempts(e.target.valueAsNumber)}
            />
          </label>
          <p>
            Request-wide proposed budget, not authorized attempts. Historical
            budgets and QC must be reconciled.
          </p>
          <code>{data.source.model_sha256.final}</code>
        </details>
        <label className="wb-request-confirm">
          <input
            type="checkbox"
            aria-label="Confirm follow-up targets"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
            required
          />
          <span>I confirm these targets for a local search request.</span>
        </label>
        {error && (
          <div className="wb-request-error" role="alert">
            {error}
          </div>
        )}
        <div className="wb-dialog-actions">
          <span>Worker disconnected. Saved requests await review.</span>
          <button
            type="button"
            className="button secondary"
            disabled={busy}
            onClick={onClose}
          >
            Cancel
          </button>
          <button
            className="button primary"
            disabled={
              !confirmed ||
              busy ||
              !Number.isInteger(attempts) ||
              attempts < 1 ||
              attempts > 20
            }
            type="submit"
          >
            {busy ? <Loader2 size={15} className="spin" /> : <Send size={15} />}
            Save follow-up request
          </button>
        </div>
      </form>
    </dialog>
  );
}

export function ResultWorkbench({
  data,
  Canvas,
  onToast,
  initialTab = "overview",
}) {
  const comparison = data.comparison;
  const baselineLabel = comparison?.baseline_label ?? "Initial";
  const finalLabel = comparison?.candidate_label ?? "Post-QC";
  const [bundle, setBundle] = useState(null),
    [error, setError] = useState("");
  const [tab, setTab] = useState(
    initialTab === "review"
      ? "issues"
      : initialTab === "quality"
        ? "metrics"
        : "overview",
  );
  const [metric, setMetric] = useState("qscore"),
    [mode, setMode] = useState(initialTab === "review" ? "final" : "compare"),
    [style, setStyle] = useState("cartoon"),
    [color, setColor] = useState(initialTab === "review" ? "issues" : "repair");
  const [density, setDensity] = useState(Boolean(data.density)),
    [alpha, setAlpha] = useState(0.3),
    [contour, setContour] = useState(data.density?.isovalue || 0),
    [linked, setLinked] = useState(true);
  const [focused, setFocused] = useState(null),
    [focusKeys, setFocusKeys] = useState([]),
    [picked, setPicked] = useState(null),
    [tool, setTool] = useState("inspect"),
    [measurement, setMeasurement] = useState([]);
  const [issueIds, setIssueIds] = useState([]),
    [manualKeys, setManualKeys] = useState([]),
    [dialogOpen, setDialogOpen] = useState(false),
    [saved, setSaved] = useState(null);
  const [customChain, setCustomChain] = useState("A"),
    [customStart, setCustomStart] = useState(""),
    [customEnd, setCustomEnd] = useState("");
  const viewer = useRef(null),
    second = useRef(null),
    active = useRef("left"),
    frame = useRef(null),
    pendingFocus = useRef(null);
  const [expanded, setExpanded] = useState(false);
  useEffect(() => {
    const sync = () => setExpanded(Boolean(frame.current && document.fullscreenElement === frame.current));
    document.addEventListener("fullscreenchange", sync);
    return () => document.removeEventListener("fullscreenchange", sync);
  }, []);
  useEffect(() => {
    if (!expanded) return;
    const escape = event => {
      if (event.key === "Escape" && !document.fullscreenElement) setExpanded(false);
    };
    document.addEventListener("keydown", escape);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", escape);
      document.body.style.overflow = overflow;
    };
  }, [expanded]);
  async function toggleFullscreen() {
    if (document.fullscreenElement === frame.current) return document.exitFullscreen();
    if (expanded) return setExpanded(false);
    try {
      await frame.current.requestFullscreen();
    } catch {
      setExpanded(true);
    }
  }
  const register = useCallback((v) => {
    viewer.current = v;
    if (v && pendingFocus.current) v.focus(pendingFocus.current);
  }, []);
  const registerSecond = useCallback((v) => {
    second.current = v;
    if (v && viewer.current?.snapshot()) v.sync(viewer.current.snapshot());
    if (v && pendingFocus.current) v.focus(pendingFocus.current);
  }, []);
  const draftKey = `cf-workbench-${data.id}-${data.source.model_sha256.final}`;
  useEffect(() => {
    let live = true;
    Promise.all([
      fetchJSON(`/cases/${data.id}/review.json`),
      fetchJSON(`/cases/${data.id}/unresolved.json`),
    ])
      .then(([review, catalog]) => {
        if (!live) return;
        if (
          review.model_sha256.initial !== data.source.model_sha256.initial ||
          review.model_sha256.final !== data.source.model_sha256.final ||
          catalog.source_model_sha256 !== data.source.model_sha256.final
        )
          throw new Error(
            "Model and metric versions do not match. Reload the result.",
          );
        setBundle({ review: { ...review, unresolved: catalog }, catalog });
        setCustomChain(review.roles.final.residues[0]?.chain || "");
        try {
          const draft = JSON.parse(localStorage.getItem(draftKey));
          if (draft) {
            setManualKeys(
              (draft.manual || []).filter((k) =>
                review.roles.final.residues.some((r) => r.key === k),
              ),
            );
            if (draft.catalog === catalog.catalog_id)
              setIssueIds(
                (draft.issues || []).filter((id) =>
                  catalog.issues.some(
                    (r) => r.id === id && r.local_search_eligible,
                  ),
                ),
              );
          }
        } catch {}
      })
      .catch((e) => {
        if (live) setError(e.message);
      });
    return () => {
      live = false;
    };
  }, [data.id, draftKey]);
  useEffect(() => {
    if (bundle)
      try {
        localStorage.setItem(
          draftKey,
          JSON.stringify({
            manual: manualKeys,
            issues: issueIds,
            catalog: bundle.catalog.catalog_id,
          }),
        );
      } catch {}
  }, [bundle, manualKeys, issueIds, draftKey]);
  useEffect(() => {
    if (mode !== "compare" || !linked || tab === "metrics") return;
    const timer = setInterval(() => {
      const from = active.current === "left" ? viewer.current : second.current,
        to = active.current === "left" ? second.current : viewer.current;
      const snap = from?.snapshot();
      if (!snap || !to) return;
      const serial = JSON.stringify(snap);
      if (serial !== JSON.stringify(to.snapshot())) {
        to.sync(snap);
      }
    }, 80);
    return () => clearInterval(timer);
  }, [mode, linked, tab]);
  useEffect(() => {
    const v = viewer.current;
    if (v)
      v.queue = v.queue
        .then(() => v.measureAtoms(measurement))
        .catch((e) => onToast(e.message));
  }, [measurement]);
  const enriched = useMemo(
    () => (bundle ? { ...data, review: bundle.review } : data),
    [data, bundle],
  );
  const residues = bundle?.review.roles.final.residues || [];
  const selectedIssues = useMemo(
    () => bundle?.catalog.issues.filter((r) => issueIds.includes(r.id)) || [],
    [bundle, issueIds],
  );
  const protectedAnchors = useMemo(
    () =>
      new Set(
        selectedIssues
          .filter((r) => r.kind === "NUMBERING_GAP")
          .flatMap((r) => r.present_keys),
      ),
    [selectedIssues],
  );
  const manual = useMemo(
    () =>
      residues.filter(
        (r) => manualKeys.includes(r.key) && !protectedAnchors.has(r.key),
      ),
    [bundle, manualKeys, protectedAnchors],
  );
  const highlightKeys = useMemo(
    () =>
      new Set([
        ...focusKeys,
        ...manualKeys,
        ...selectedIssues.flatMap((r) => r.present_keys),
      ]),
    [focusKeys, manualKeys, selectedIssues],
  );
  const highlights = useMemo(
    () => residues.filter((r) => highlightKeys.has(r.key)),
    [bundle, highlightKeys],
  );
  const targetCount = useMemo(
    () =>
      new Set([
        ...manual.map((r) => r.key),
        ...selectedIssues.flatMap((r) =>
          r.kind === "NUMBERING_GAP" ? r.missing_keys : r.present_keys,
        ),
      ]).size,
    [manual, selectedIssues],
  );
  const focusRegion = (region) => {
    pendingFocus.current = region;
    viewer.current?.focus(region);
    second.current?.focus(region);
  };
  const changeTab = (next) => {
    if (next !== tab) reset();
    setTab(next);
    if (next === "issues") {
      setMode("final");
      setColor("issues");
    }
    if (next === "overview") {
      setMode("compare");
      setColor("repair");
    }
  };
  const openMetric = (key) => {
    setMetric(key);
    setTab("metrics");
  };
  const focusRetained = (r) => {
    setFocused(r);
    setFocusKeys(r.edited.map((n) => `${r.chain}:${n}`));
    setPicked(null);
    focusRegion(r);
  };
  const focusIssue = (r) => {
    setFocused(r);
    setFocusKeys(r.present_keys);
    setPicked(null);
    focusRegion(r);
  };
  const toggleIssue = (id) => {
    setIssueIds((previous) =>
      previous.includes(id)
        ? previous.filter((k) => k !== id)
        : [...previous, id],
    );
    setSaved(null);
  };
  const locateRecords = (keys, role) => {
    setTab("overview");
    setMode(role);
    setColor(
      metric === "qscore"
        ? "qscore"
        : metric === "rama"
          ? "rama"
          : metric === "rotamer"
            ? "rotamer"
            : "clash",
    );
    setFocusKeys(keys);
    setFocused(null);
    const points = bundle.review.roles[role].residues.filter((r) =>
      keys.includes(r.key),
    );
    if (points[0]) {
      setPicked({ ...points[0], role });
      focusRegion({
        chain: points[0].chain,
        start: Math.min(
          ...points
            .filter((r) => r.chain === points[0].chain)
            .map((r) => r.seq),
        ),
        end: Math.max(
          ...points
            .filter((r) => r.chain === points[0].chain)
            .map((r) => r.seq),
        ),
      });
    }
  };
  const onPick = (atom) => {
    setFocused(null);
    pendingFocus.current = null;
    setPicked(atom);
    setFocusKeys([atom.key]);
    if (tool === "select" && residues.some((r) => r.key === atom.key)) {
      setManualKeys((previous) => [...new Set([...previous, atom.key])]);
      setSaved(null);
    }
    if (tool === "measure")
      setMeasurement((previous) =>
        previous.length === 1 ? [...previous, atom] : [atom],
      );
  };
  const reset = () => {
    viewer.current?.reset();
    if (mode === "compare" && linked)
      second.current?.sync(viewer.current?.snapshot());
    else second.current?.reset();
    setFocusKeys([]);
    setFocused(null);
    setPicked(null);
    pendingFocus.current = null;
  };
  const selectedResidue = picked
    ? bundle?.review.roles[picked.role || "final"].residues.find(
        (r) => r.key === picked.key,
      )
    : null;
  const distance =
    measurement.length === 2
      ? Math.hypot(
          ...measurement[0].xyz.map((v, i) => v - measurement[1].xyz[i]),
        )
      : null;
  if (error)
    return (
      <div className="error-banner" role="alert">
        {error}
        <button className="wb-inline-command" onClick={() => location.reload()}>
          Reload
        </button>
      </div>
    );
  if (!bundle)
    return (
      <div className="page-loading">
        <Loader2 size={20} className="spin" />
        Loading result and source metrics
      </div>
    );
  const counts = Object.fromEntries(
    ["recommended", "density", "hold"].map((g) => [
      g,
      bundle.catalog.issues.filter((r) => issueGroup(r) === g).length,
    ]),
  );
  const issuesAvailable = bundle.catalog.import_status !== "not_imported";
  return (
    <div className="result-workbench">
      <header className="wb-result-header">
        <div>
          <div className="wb-result-meta">
            {comparison ? <span>Expert review</span> : <a href="#/examples">Archived result</a>}
            <span>/</span>
            <strong>{data.id}</strong>
            <span>{data.emd}</span>
            <span>{data.resolution.toFixed(2)} Å</span>
          </div>
          <h1>
            {data.name}
            <span className="wb-complete">
              <CheckCircle2 size={13} />
              {comparison ? "Evaluated candidate · Not promoted" : "Completed · Post-QC"}
            </span>
          </h1>
          <p>{data.description}</p>
          {comparison && <p>{comparison.review_note}</p>}
        </div>
        <div className="wb-downloads">
          <a className="button primary" href={data.artifact_url}>
            <Download size={16} />
            Download results
          </a>
          <details>
            <summary>
              <ChevronDown size={16} />
              <span className="sr-only">More downloads</span>
            </summary>
            <div className="wb-download-menu">
              <a href={data.artifact_url}>Result archive</a>
              {!comparison && <a href={`/api/examples/${data.id}/desktop-tools`}>
                ChimeraX / Coot bundle
              </a>}
              {!comparison && <a href={`/api/examples/${data.id}/native-map`}>
                Full-resolution source map
              </a>}
              {comparison && <a href={data.downloads?.initial ?? data.models.initial}>Download CryoForge baseline</a>}
              {comparison && <a href={data.downloads?.final ?? data.models.final}>Download evaluated candidate</a>}
              <a href={`/cases/${data.id}/repair_regions.csv`} download>
                {comparison ? "Candidate regions CSV" : "Retained regions CSV"}
              </a>
              <a href={`/cases/${data.id}/provenance.json`} download>
                Source and provenance
              </a>
            </div>
          </details>
        </div>
      </header>
      <div className="wb-result-overview">
        <div>
          <CheckCircle2 size={17} />
          <span>
            {comparison ? "Candidate changes" : "Retained changes"}
            <strong>
              {countLabel(data.regions.length, "region")}{" "}
              <small>/ {countLabel(data.edited_residues, "residue")}</small>
            </strong>
          </span>
        </div>
        <button onClick={() => changeTab("issues")}>
          <ListChecks size={18} />
          <span>
            Unresolved regions
            <strong>
              {issuesAvailable ? countLabel(counts.recommended + counts.density, "issue") : "Not imported"}{" "}
              <small>
                {issuesAvailable ? `Recommended ${counts.recommended} · Review ${counts.density}` : comparison ? "No staged issue ledger" : "Stage1/2 history unavailable"}
              </small>
            </strong>
          </span>
          <ArrowRight size={15} />
        </button>
        <div>
          <LockKeyhole size={17} />
          <span>
            Outside local scope
            <strong>{issuesAvailable ? countLabel(counts.hold, "issue") : "N/A"}</strong>
          </span>
        </div>
      </div>
      <nav className="wb-result-tabs" aria-label="Result views" role="tablist">
        {[
          ["overview", "Results", Box],
          ["issues", "Unresolved regions", ListChecks],
          ["metrics", "Metrics", BarChart3],
        ].map(([id, title, Icon]) => (
          <button
            key={id}
            role="tab"
            aria-selected={tab === id}
            className={tab === id ? "active" : ""}
            onClick={() => changeTab(id)}
          >
            <Icon size={17} />
            {title}
            {id === "issues" && issuesAvailable && <b>{counts.recommended + counts.density}</b>}
          </button>
        ))}
      </nav>
      {tab === "overview" && (
        <SummaryMetrics metrics={data.metrics} onOpen={openMetric} />
      )}
      <div
        className={`wb-analysis ${tab === "metrics" ? "wb-analysis-parked" : ""}`}
        aria-hidden={tab === "metrics"}
        inert={tab === "metrics" ? true : undefined}
      >
        <section className={`wb-molecular-tool ${expanded ? "wb-expanded-view" : ""}`} ref={frame}>
          <div className="wb-view-toolbar">
            <div className="wb-view-mode" aria-label="Model comparison mode">
              {[
                ["compare", "Compare"],
                ["initial", comparison ? "Baseline only" : "Initial only"],
                ["final", comparison ? "Candidate only" : "Post-QC only"],
              ].map(([id, title]) => (
                <button
                  key={id}
                  className={mode === id ? "active" : ""}
                  aria-pressed={mode === id}
                  onClick={() => {
                    setMode(id);
                    if (picked && id !== "compare" && picked.role !== id) {
                      const counterpart = bundle.review.roles[id].residues.find(r => r.key === picked.key);
                      setPicked(counterpart ? {...counterpart, role: id} : null);
                      setFocusKeys([]);
                    }
                  }}
                >
                  {title}
                </button>
              ))}
            </div>
            <div className="wb-view-actions">
              <ToolButton
                icon={RotateCcw}
                label="Fit whole structure"
                onClick={reset}
              />
              <ToolButton
                icon={Camera}
                label="Download structure image"
                onClick={() => viewer.current?.screenshot()}
              />
              <button className="wb-expand-button" aria-pressed={expanded} onClick={toggleFullscreen}>
                {expanded ? <Minimize2 size={16}/> : <Maximize2 size={16}/>}
                {expanded ? "Exit full screen" : "Full screen"}
              </button>
            </div>
          </div>
          <div className="wb-view-footer">
            <label>
              Show on structure
              <select
                aria-label="Model coloring"
                value={color}
                onChange={(e) => { reset(); setColor(e.target.value); }}
              >
                <option value="repair">{comparison ? "Candidate changes" : "Repaired regions"}</option>
                {!comparison && <option value="issues">Unresolved regions (Post-QC)</option>}
                <option value="qscore">Residue Q-score</option>
                <option value="rama">Ramachandran outliers</option>
                <option value="rotamer">Rotamer outliers</option>
                <option value="clash">Probe overlap</option>
              </select>
            </label>
            <StructureLocator data={data} bundle={bundle} layer={color} mode={mode} focused={focused} picked={picked}
              onReset={reset} onRegion={color === "issues" ? focusIssue : focusRetained}
              onResidue={(r,role) => {
                setFocused(null);
                setPicked({...r,role});
                setFocusKeys([]);
                focusRegion({chain:r.chain, start:r.seq, end:r.seq});
              }}/>
            <div className="wb-structure-legend">
              {color === "repair" ? (
                <>
                  <span>
                    <i className="initial" />
                    {comparison ? "Baseline sites" : "Initial sites"}
                  </span>
                  <span>
                    <i className="final" />
                    {comparison ? "Candidate changes" : "Retained changes"}
                  </span>
                  <span>
                    <i className="unchanged" />
                    Unchanged
                  </span>
                </>
              ) : color === "qscore" ? (
                <span className="wb-q-legend">
                  <i />
                  Low ≤0.20 · 0.50 · High ≥0.80
                </span>
              ) : color === "issues" ? (
                <>
                  <span>
                    <i className="problem" />
                    Backbone / geometry
                  </span>
                  <span>
                    <i className="target" />
                    Gap anchors
                  </span>
                  <span><i className="wb-scope-hold" />Scope hold</span>
                </>
              ) : color === "clash" ? (
                <><span className="wb-overlap-legend"><i/>Max overlap · 0.4–1.2+ Å</span>
                <span><i className="unchanged"/>No listed contact</span></>
              ) : (
                <>
                  <span>
                    <i className="problem" />
                    Archived outliers
                  </span>
                  <span>
                    <i className="unchanged" />
                    Not listed
                  </span>
                </>
              )}
              {color === "qscore" && <span><i className="wb-missing-q"/>N/A</span>}
            </div>
          </div>
          <div
            className={`wb-viewer-stage ${mode === "compare" ? "compare" : ""}`}
          >
            <div
              className="wb-viewer-side"
              onPointerDown={() => {
                active.current = "left";
              }}
            >
              <Canvas
                data={enriched}
                mode={mode === "compare" ? "initial" : mode}
                style={style}
                color={color}
                density={density}
                alpha={alpha}
                contour={contour}
                selection={highlights}
                onPick={onPick}
                onViewer={register}
              />
              <span
                className={`wb-model-label ${mode === "compare" || mode === "initial" ? "initial" : "final"}`}
              >
                {mode === "compare" || mode === "initial" ? baselineLabel : finalLabel}
              </span>
            </div>
            <div
              className={`wb-viewer-side ${mode === "compare" ? "" : "wb-secondary-parked"}`}
              aria-hidden={mode !== "compare"}
              inert={mode !== "compare" ? true : undefined}
              onPointerDown={() => {
                active.current = "right";
              }}
            >
              <Canvas
                data={enriched}
                mode="final"
                style={style}
                color={color}
                density={density}
                alpha={alpha}
                contour={contour}
                selection={highlights}
                onViewer={registerSecond}
                onPick={onPick}
              />
              <span className="wb-model-label final">{finalLabel}</span>
            </div>
            {(focused || selectedResidue) && (
              <div className="wb-current-region">
                <Focus size={13} />
                <span>
                  {focused
                    ? rangeName(focused)
                    : `${picked.key} ${selectedResidue?.name || ""}`}
                </span>
                {focused?.kind === "NUMBERING_GAP" && <span>Gap anchors</span>}
                {focused?.recommendation === "scope_hold" && <span>Scope hold</span>}
                {selectedResidue && !focused && (
                  <span>{
                    color === "clash" ? "Max overlap" : color === "rama" ? "Ramachandran" :
                    color === "rotamer" ? "Rotamer" : "Q-score"
                  } · {(mode === "compare" ? ["initial", "final"] : [mode]).map(role => {
                    const row = bundle.review.roles[role].residues.find(r => r.key === picked.key);
                    return (role === "initial" ? "Initial " : "Post-QC ") + residueMetric(row, color);
                  }).join(" → ")}</span>
                )}
                <button aria-label="Clear focus" onClick={reset}>
                  <X size={13} />
                </button>
              </div>
            )}
            {measurement.length > 0 && (
              <div className="wb-measurement">
                {measurement.map((r) => `${r.key} ${r.atom}`).join(" / ")}
                <strong>
                  {distance == null
                    ? "1 / 2 atoms selected"
                    : `${format(distance, 2)} Å`}
                </strong>
                <ToolButton
                  icon={X}
                  label="Clear measurement"
                  onClick={() => setMeasurement([])}
                />
              </div>
            )}
          </div>
          <details className="wb-display-settings">
            <summary>
              <Settings2 size={14} />
              Display and expert tools
            </summary>
            <div className="wb-display-controls">
              <label>
                <input
                  type="checkbox"
                  checked={density}
                  onChange={(e) => setDensity(e.target.checked)}
                />
                Experimental density
              </label>
              <label>
                Opacity
                <input
                  type="range"
                  aria-label="Density opacity"
                  min="0"
                  max="100"
                  value={Math.round(alpha * 100)}
                  onChange={(e) => setAlpha(Number(e.target.value) / 100)}
                />
                {Math.round(alpha * 100)}%
              </label>
              <label>
                Contour
                <input
                  type="number"
                  aria-label="Density contour"
                  step="0.01"
                  value={contour}
                  onChange={(e) => {
                    if (Number.isFinite(e.target.valueAsNumber))
                      setContour(e.target.valueAsNumber);
                  }}
                />
              </label>
              <label>
                Representation
                <select
                  aria-label="Representation"
                  value={style}
                  onChange={(e) => setStyle(e.target.value)}
                >
                  <option value="cartoon">Cartoon</option>
                  <option value="backbone">Backbone</option>
                  <option value="atoms">Atoms</option>
                </select>
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={linked}
                  onChange={(e) => setLinked(e.target.checked)}
                />
                Link cameras
              </label>
              <span className="wb-data-note">
                Display map: {data.density?.downsample}× downsampled; not a
                refinement input
              </span>
            </div>
            <div className="wb-custom-tools">
              <span>Mouse tools</span>
              {[
                ["inspect", MousePointer2, "Inspect residue"],
                ["select", SquareMousePointer, "Custom residues"],
                ["measure", Ruler, "Atom distance"],
              ].map(([id, Icon, title]) => (
                <ToolButton
                  key={id}
                  icon={Icon}
                  label={title}
                  active={tool === id}
                  onClick={() => {
                    setTool(id);
                    if (id === "measure") setStyle("atoms");
                  }}
                />
              ))}
              <label>
                Chain
                <select
                  aria-label="Custom chain"
                  value={customChain}
                  onChange={(e) => setCustomChain(e.target.value)}
                >
                  {[...new Set(residues.map((r) => r.chain))].map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              <input
                aria-label="Custom range start"
                type="number"
                placeholder="Start"
                value={customStart}
                onChange={(e) => setCustomStart(e.target.value)}
              />
              <span>–</span>
              <input
                aria-label="Custom range end"
                type="number"
                placeholder="End"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
              />
              <button
                className="wb-inline-command"
                disabled={
                  customStart === "" ||
                  customEnd === "" ||
                  Number(customEnd) < Number(customStart)
                }
                onClick={() => {
                  const keys = residues
                    .filter(
                      (r) =>
                        r.chain === customChain &&
                        r.seq >= Number(customStart) &&
                        r.seq <= Number(customEnd),
                    )
                    .map((r) => r.key);
                  if (!keys.length)
                    return onToast("No modeled residues in this range.");
                  setManualKeys((previous) => [
                    ...new Set([...previous, ...keys]),
                  ]);
                  setSaved(null);
                }}
              >
                <Plus size={14} />
                Add range
              </button>
            </div>
            {manual.length > 0 && (
              <div className="wb-manual-targets">
                <span>Custom selection: {manual.length} residues</span>
                <button
                  className="wb-inline-command"
                  onClick={() => {
                    setManualKeys([]);
                    setSaved(null);
                  }}
                >
                  Clear custom selection
                </button>
              </div>
            )}
          </details>
        </section>
        {tab === "issues" ? (
          <PendingPanel
            catalog={bundle.catalog}
            selected={issueIds}
            focused={focused?.stage ? focused : null}
            onToggle={toggleIssue}
            onFocus={focusIssue}
          />
        ) : (
          <RetainedPanel
            data={data}
            selected={focused?.edited ? focused : null}
            onFocus={focusRetained}
          />
        )}
      </div>
      <div hidden={tab !== "metrics"}>
        <MetricDistributions
          data={data}
          review={bundle.review}
          metric={metric}
          onMetric={setMetric}
          onLocate={locateRecords}
        />
      </div>
      {tab !== "metrics" && targetCount > 0 && (
        <div className="wb-request-bar">
          <div>
            <strong>
              Selected {countLabel(selectedIssues.length, "region")}
              {manual.length
                ? ` + ${countLabel(manual.length, "custom residue")}`
                : ""}
            </strong>
            <span>
              {targetCount
                ? `${countLabel(targetCount, "target residue")} · Protected gap anchors · Original QC`
                : "No follow-up targets selected"}
            </span>
          </div>
          {(issueIds.length > 0 || manualKeys.length > 0) && (
            <button
              className="wb-inline-command"
              onClick={() => {
                setIssueIds([]);
                setManualKeys([]);
                setSaved(null);
              }}
            >
              Clear
            </button>
          )}
          {saved ? (
            <>
              <span className="wb-saved-request">
                <Check size={14} />
                Request saved. Awaiting review
              </span>
              <a
                className="button secondary"
                href={`/api/review-requests/${saved.id}/archive`}
              >
                <Download size={15} />
                Request bundle
              </a>
              <a className="button primary" href="#/reviews">
                View my tasks
              </a>
            </>
          ) : (
            <button
              className="button primary"
              disabled={!targetCount}
              onClick={() => setDialogOpen(true)}
            >
              <Send size={15} />
              Request local repair
            </button>
          )}
        </div>
      )}
      <div className="wb-result-footnote">
        <Info size={13} />
        <span>
          Unresolved regions require review. Follow-up requests are saved
          locally; no compute is dispatched.
        </span>
      </div>
      {dialogOpen && (
        <RequestDialog
          data={data}
          catalog={bundle.catalog}
          issues={selectedIssues}
          manual={manual}
          viewer={viewer}
          onClose={() => setDialogOpen(false)}
          onSaved={(result) => {
            setSaved(result);
            onToast("Follow-up saved. No repair dispatched.");
          }}
        />
      )}
    </div>
  );
}
