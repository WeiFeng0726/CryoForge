import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowLeft,
  ArrowRight,
  Atom,
  Check,
  ChevronRight,
  Download,
  Focus,
  Info,
  Loader2,
  MousePointer2,
  Plus,
  Ruler,
  Search,
  Send,
  ShieldCheck,
  SquareMousePointer,
  Trash2,
  X,
} from "lucide-react";
import "./expert-review.css";
import { UnresolvedIssues } from "./UnresolvedIssues";

const fmt = (v, digits = 3) => (v == null ? "N/A" : v.toFixed(digits));
const label = (r) => `${r.chain}:${r.seq}${r.icode || ""}`;
const COLORS = ["#3d78ac", "#f4f5f3", "#b8314f"];
const tools = [
  ["inspect", MousePointer2, "Inspect residue"],
  ["select", SquareMousePointer, "Select residues"],
  ["measure", Ruler, "Measure atom distance"],
];
const coloring = [
  ["qscore", "Q-score"],
  ["rama", "Ramachandran outliers"],
  ["rotamer", "Rotamer outliers"],
  ["clash", "Probe overlap"],
  ["repair", "Repair sites"],
];

async function json(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok)
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Request failed. Check the selected region and request fields.",
    );
  return data;
}
function Icon({ icon: Component, title, active, ...props }) {
  return (
    <button
      className={`icon-button ${active ? "active" : ""}`}
      title={title}
      aria-label={title}
      aria-pressed={active}
      {...props}
    >
      <Component size={17} />
    </button>
  );
}
function saveJSON(name, value) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function ResidueProfile({ residues, selected, onPick }) {
  const width = 1000,
    height = 106;
  const x = (i) => 28 + (i / Math.max(1, residues.length - 1)) * (width - 48);
  const y = (q) => 78 - ((Math.max(-0.2, Math.min(1, q)) + 0.2) / 1.2) * 68;
  let path = "",
    open = false;
  residues.forEach((r, i) => {
    if (i && r.seq > residues[i - 1].seq + 1) open = false;
    if (r.q == null) {
      open = false;
      return;
    }
    path += `${open ? "L" : "M"}${x(i)} ${y(r.q)} `;
    open = true;
  });
  return (
    <svg
      className="residue-profile"
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label="Residue Q-score profile"
    >
      {[0, 0.5, 1].map((v) => (
        <g key={v}>
          <line x1="28" x2="980" y1={y(v)} y2={y(v)} stroke="#e5e9ec" />
          <text
            x="20"
            y={y(v) + 3}
            textAnchor="end"
            fontSize="9"
            fill="#81909c"
          >
            {v}
          </text>
        </g>
      ))}
      <path d={path} fill="none" stroke="#4c819c" strokeWidth="1.4" />
      {residues
        .filter((r) => selected.has(r.key))
        .map((r) => (
          <line
            key={r.key}
            x1={x(residues.indexOf(r))}
            x2={x(residues.indexOf(r))}
            y1="8"
            y2="84"
            stroke="#e6b552"
            opacity=".65"
            strokeWidth="3"
          />
        ))}
      {residues.map((r, i) => (
        <rect
          key={r.key}
          x={x(i) - Math.max(1, 470 / residues.length)}
          y="6"
          width={Math.max(2, 940 / residues.length)}
          height="78"
          fill="transparent"
          role="button"
          tabIndex={i % 25 === 0 ? 0 : -1}
          aria-label={`Inspect ${label(r)} Q-score ${fmt(r.q)}`}
          onClick={() => onPick(r)}
          onKeyDown={(e) => {
            if (e.key === "Enter") onPick(r);
          }}
        >
          <title>
            {label(r)} {r.name}: {fmt(r.q)}
          </title>
        </rect>
      ))}
      {residues
        .filter((_, i) => i === 0 || i === residues.length - 1 || i % 100 === 0)
        .map((r) => (
          <text
            key={r.key}
            x={x(residues.indexOf(r))}
            y="101"
            textAnchor="middle"
            fontSize="10"
            fill="#71808c"
          >
            {r.seq}
          </text>
        ))}
    </svg>
  );
}
function RamaPlot({ records, onPick }) {
  return (
    <div className="rama-view">
      <div>
        <h3>Ramachandran outlier records</h3>
        <span className="subtle">Archived records only</span>
      </div>
      <svg
        viewBox="0 0 430 300"
        role="img"
        aria-label="Ramachandran outlier plot"
      >
        {[-180, -90, 0, 90, 180].map((v) => (
          <g key={v}>
            <line
              x1={50 + ((v + 180) / 360) * 300}
              x2={50 + ((v + 180) / 360) * 300}
              y1="15"
              y2="255"
              stroke="#e7ebee"
            />
            <line
              x1="50"
              x2="350"
              y1={255 - ((v + 180) / 360) * 240}
              y2={255 - ((v + 180) / 360) * 240}
              stroke="#e7ebee"
            />
            <text
              x={50 + ((v + 180) / 360) * 300}
              y="274"
              textAnchor="middle"
              fontSize="10"
              fill="#7a8791"
            >
              {v}
            </text>
            <text
              x="40"
              y={259 - ((v + 180) / 360) * 240}
              textAnchor="end"
              fontSize="10"
              fill="#7a8791"
            >
              {v}
            </text>
          </g>
        ))}
        <text x="200" y="296" textAnchor="middle" fontSize="12">
          {"\u03c6 (degrees)"}
        </text>
        <text x="12" y="140" fontSize="12" transform="rotate(-90 12 140)">
          {"\u03c8 (degrees)"}
        </text>
        {records.map((r, i) => (
          <circle
            key={i}
            cx={50 + ((r.phi + 180) / 360) * 300}
            cy={255 - ((r.psi + 180) / 360) * 240}
            r="5"
            fill="#bd4b63"
            stroke="white"
            role="button"
            tabIndex="0"
            aria-label={`Inspect Ramachandran outlier ${r.key}`}
            onClick={() => onPick(r.key)}
            onKeyDown={(e) => {
              if (e.key === "Enter") onPick(r.key);
            }}
          >
            <title>
              {r.key}: phi {fmt(r.phi, 1)}, psi {fmt(r.psi, 1)};{" "}
              {r.residue_type}
            </title>
          </circle>
        ))}
      </svg>
    </div>
  );
}

export function ExpertReview({ data, Canvas, onToast }) {
  const [review, setReview] = useState(null),
    [loadError, setLoadError] = useState("");
  const [role, setRole] = useState("final"),
    [style, setStyle] = useState("cartoon"),
    [color, setColor] = useState("qscore");
  const [density, setDensity] = useState(true),
    [alpha, setAlpha] = useState(0.3),
    [contour, setContour] = useState(data.density?.isovalue || 0);
  const [tool, setTool] = useState("inspect"),
    [operation, setOperation] = useState("add");
  const [selected, setSelected] = useState([]),
    [inspected, setInspected] = useState(null),
    [measurement, setMeasurement] = useState([]);
  const [issueIds, setIssueIds] = useState([]),
    [issuesConfirmed, setIssuesConfirmed] = useState(false);
  const [chain, setChain] = useState(""),
    [start, setStart] = useState(""),
    [end, setEnd] = useState("");
  const [filter, setFilter] = useState("all"),
    [query, setQuery] = useState(""),
    [threshold, setThreshold] = useState(0.4),
    [plot, setPlot] = useState("residues");
  const [sequenceOffset, setSequenceOffset] = useState(0),
    [note, setNote] = useState(""),
    [attempts, setAttempts] = useState(8);
  const [saved, setSaved] = useState(null),
    [error, setError] = useState(""),
    [saving, setSaving] = useState(false);
  const viewer = useRef(null),
    drag = useRef(null),
    clientKey = useRef(crypto.randomUUID());
  const draftKey = `cryoforge-review-draft-${data.id}-${data.source.model_sha256.final}`;
  useEffect(() => {
    let live = true;
    Promise.all([
      json(`/cases/${data.id}/review.json`),
      json(`/cases/${data.id}/unresolved.json`),
    ])
      .then(([value, catalog]) => {
        if (live) {
          setReview({ ...value, unresolved: catalog });
          setChain(value.roles.final.residues[0]?.chain || "");
          try {
            const draft = JSON.parse(localStorage.getItem(draftKey) || "null");
            if (draft) {
              const keys = new Set(
                value.roles.final.residues.map((r) => r.key),
              );
              setSelected(draft.selected.filter((k) => keys.has(k)));
              setNote(draft.note || "");
              setAttempts(draft.attempts || 8);
              if (draft.catalog_id === catalog.catalog_id)
                setIssueIds(
                  (draft.issue_ids || []).filter((id) =>
                    catalog.issues.some(
                      (r) => r.id === id && r.local_search_eligible,
                    ),
                  ),
                );
            }
          } catch {}
        }
      })
      .catch((e) => {
        if (live) setLoadError(e.message);
      });
    return () => {
      live = false;
    };
  }, [data.id, draftKey]);
  useEffect(() => {
    if (review)
      try {
        localStorage.setItem(
          draftKey,
          JSON.stringify({
            selected,
            note,
            attempts,
            issue_ids: issueIds,
            catalog_id: review.unresolved.catalog_id,
          }),
        );
      } catch {}
  }, [review, selected, note, attempts, issueIds, draftKey]);
  const selectedSet = useMemo(() => new Set(selected), [selected]);
  const finalResidues = review?.roles.final.residues || [];
  const residues = review?.roles[role].residues || [];
  const selectedResidues = useMemo(
    () => finalResidues.filter((r) => selectedSet.has(r.key)),
    [review, selectedSet],
  );
  const selectedIssues =
    review?.unresolved.issues.filter((r) => issueIds.includes(r.id)) || [];
  const highlightKeys = new Set([
    ...selected,
    ...selectedIssues.flatMap((r) => r.present_keys),
  ]);
  const highlightResidues = finalResidues.filter((r) =>
    highlightKeys.has(r.key),
  );
  const targetKeys = new Set([
    ...selected,
    ...selectedIssues.flatMap((r) =>
      r.kind === "NUMBERING_GAP" ? r.missing_keys : r.present_keys,
    ),
  ]);
  const targetCount = targetKeys.size;
  const toggleIssue = (id) => {
    setIssueIds((previous) =>
      previous.includes(id)
        ? previous.filter((k) => k !== id)
        : [...previous, id],
    );
    setIssuesConfirmed(false);
    setSaved(null);
  };
  const chainResidues = residues.filter((r) => r.chain === chain);
  const sequence = chainResidues.slice(sequenceOffset, sequenceOffset + 64);
  const enriched = useMemo(() => ({ ...data, review }), [data, review]);
  const register = useCallback((v) => {
    viewer.current = v;
  }, []);
  const apply = (keys, method = operation) => {
    const valid = new Set(finalResidues.map((r) => r.key));
    keys = keys.filter((k) => valid.has(k));
    setSaved(null);
    setError("");
    setSelected((previous) =>
      method === "replace"
        ? [...new Set(keys)]
        : method === "remove"
          ? previous.filter((k) => !keys.includes(k))
          : [...new Set([...previous, ...keys])],
    );
  };
  const inspect = (r, focus = false) => {
    if (!r) return;
    setInspected(r);
    setChain(r.chain);
    const list = residues.filter((x) => x.chain === r.chain),
      index = list.findIndex((x) => x.key === r.key);
    setSequenceOffset(Math.max(0, index - 26));
    if (focus)
      viewer.current?.focus({ chain: r.chain, start: r.seq, end: r.seq });
  };
  const pick = (atom) => {
    const r = review?.roles[atom.role]?.residues.find(
      (r) => r.key === atom.key,
    );
    inspect(r);
    if (tool === "select") apply([atom.key]);
    if (tool === "measure")
      setMeasurement((previous) =>
        previous.length === 1 ? [...previous, atom] : [atom],
      );
  };
  const pickSequence = (r) => {
    inspect(r, true);
    apply([r.key]);
  };
  const beginDrag = (r, e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    drag.current = { start: r, base: [...selected], method: operation };
    apply([r.key]);
    setInspected(r);
  };
  const extendDrag = (r) => {
    const d = drag.current;
    if (!d || d.start.chain !== r.chain) return;
    const a = chainResidues.findIndex((x) => x.key === d.start.key),
      b = chainResidues.findIndex((x) => x.key === r.key);
    const keys = chainResidues
      .slice(Math.min(a, b), Math.max(a, b) + 1)
      .map((x) => x.key);
    const valid = new Set(finalResidues.map((x) => x.key));
    const present = keys.filter((k) => valid.has(k));
    setSelected(
      d.method === "replace"
        ? present
        : d.method === "remove"
          ? d.base.filter((k) => !present.includes(k))
          : [...new Set([...d.base, ...present])],
    );
    setSaved(null);
  };
  useEffect(() => {
    const end = () => {
      drag.current = null;
    };
    window.addEventListener("pointerup", end);
    return () => window.removeEventListener("pointerup", end);
  }, []);
  const filtered = residues.filter(
    (r) =>
      (!query ||
        `${r.key} ${r.name}`.toLowerCase().includes(query.toLowerCase())) &&
      (filter === "all" ||
        (filter === "rama" && r.rama.length) ||
        (filter === "rotamer" && r.rotamer.length) ||
        (filter === "clash" && r.max_overlap_A != null) ||
        (filter === "qscore" && r.q != null && r.q <= threshold) ||
        (filter === "selected" && selectedSet.has(r.key))),
  );
  const validation = review?.roles[role].validation;
  const inspectedCurrent = inspected
    ? residues.find((r) => r.key === inspected.key)
    : null;
  const before = inspected
    ? review?.roles.initial.residues.find((r) => r.key === inspected.key)
    : null;
  const after = inspected
    ? finalResidues.find((r) => r.key === inspected.key)
    : null;
  const distance =
    measurement.length === 2
      ? Math.hypot(
          ...measurement[0].xyz.map((v, i) => v - measurement[1].xyz[i]),
        )
      : null;
  useEffect(() => {
    const v = viewer.current;
    if (v)
      v.queue = v.queue
        .then(() => v.measureAtoms(measurement))
        .catch((e) => setError(e.message));
  }, [measurement]);
  const submit = async () => {
    setError("");
    setSaving(true);
    const snap = viewer.current?.snapshot();
    const payload = {
      case: data.id,
      source_model_sha256: data.source.model_sha256.final,
      residue_keys: selected,
      unresolved_issue_ids: issueIds,
      unresolved_catalog_id: issueIds.length
        ? review.unresolved.catalog_id
        : null,
      unresolved_confirmation: issuesConfirmed,
      note,
      requested_attempts: attempts,
      client_key: clientKey.current,
      camera: snap
        ? {
            position: [...snap.position],
            target: [...snap.target],
            up: [...snap.up],
          }
        : null,
    };
    try {
      const result = await json("/api/review-requests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      setSaved(result);
      clientKey.current = crypto.randomUUID();
      onToast("Expert request saved locally. No repair submitted.");
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };
  if (loadError) return <div className="error-banner">{loadError}</div>;
  if (!review)
    return (
      <div className="page-loading">
        <Loader2 className="spin" size={22} />
        Loading archived validation
      </div>
    );
  return (
    <div className="expert-review">
      <div className="expert-header">
        <h2>Expert review</h2>
        <div className="expert-header-actions">
          <a
            href={`/api/examples/${data.id}/desktop-tools`}
            className="text-button"
            title="ChimeraX / Coot bundle with display density; original full map is a separate download"
          >
            <Download size={14} />
            Desktop tools
          </a>
          <a href="#/reviews" className="text-button">
            Review requests <ChevronRight size={14} />
          </a>
        </div>
      </div>
      <div className="review-grid">
        <section className="structure-tool expert-structure">
          <div className="viewer-toolbar">
            <div className="review-tool-modes">
              {tools.map(([id, I, title]) => (
                <Icon
                  key={id}
                  icon={I}
                  title={title}
                  active={tool === id}
                  onClick={() => {
                    setTool(id);
                    if (id === "measure") setStyle("atoms");
                  }}
                />
              ))}
            </div>
            <select
              aria-label="Review model"
              value={role}
              onChange={(e) => {
                setRole(e.target.value);
                setMeasurement([]);
                setInspected(null);
                setSequenceOffset(0);
              }}
            >
              <option value="final">Post-QC</option>
              <option value="initial">Initial</option>
            </select>
            <select
              aria-label="Review representation"
              value={style}
              onChange={(e) => setStyle(e.target.value)}
            >
              <option value="cartoon">Cartoon</option>
              <option value="backbone">Backbone</option>
              <option value="atoms">Atoms</option>
            </select>
            <Icon
              icon={Focus}
              title="Fit review structure"
              onClick={() => viewer.current?.reset()}
            />
          </div>
          <div className="review-canvas">
            <Canvas
              data={enriched}
              mode={role}
              style={style}
              color={color}
              density={density}
              alpha={alpha}
              contour={contour}
              selection={highlightResidues}
              onViewer={register}
              onPick={pick}
            />
            <div className="review-scene-label">
              {role === "final" ? "Post-QC" : "Initial"}
              <span>
                {tool === "select"
                  ? "Residue selection"
                  : tool === "measure"
                    ? "Atom distance"
                    : "Inspection"}
              </span>
            </div>
            {inspectedCurrent && (
              <div className="picked-residue" data-testid="picked-residue">
                <Atom size={14} />
                <strong>
                  {label(inspectedCurrent)} {inspectedCurrent.name}
                </strong>
                <span>Q {fmt(inspectedCurrent.q)}</span>
              </div>
            )}
            {measurement.length > 0 && (
              <div className="distance-result">
                {measurement.map((a) => `${a.key} ${a.atom}`).join(" / ")}
                <strong>
                  {distance == null
                    ? "1 / 2 atoms"
                    : `${fmt(distance, 2)} \u00c5`}
                </strong>
                <Icon
                  icon={X}
                  title="Clear atom measurement"
                  onClick={() => setMeasurement([])}
                />
              </div>
            )}
          </div>
          <div className="review-color-row">
            <label>
              Color
              <select
                aria-label="Validation coloring"
                value={color}
                onChange={(e) => setColor(e.target.value)}
              >
                {coloring.map(([id, name]) => (
                  <option key={id} value={id}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            {color === "qscore" ? (
              <span className="review-color-legend">
                <i
                  style={{
                    background: `linear-gradient(90deg,${COLORS.join(",")})`,
                  }}
                />
                0.20 / 0.50 / 0.80
              </span>
            ) : color === "rama" || color === "rotamer" ? (
              <span className="review-color-legend">
                <b className="outlier-dot" />
                Outlier record <b className="unlisted-dot" />
                Not listed
              </span>
            ) : color === "clash" ? (
              <span className="review-color-legend">
                <b className="outlier-dot" />
                Larger overlap / darker red
              </span>
            ) : (
              <span className="subtle">Initial orange / Post-QC green</span>
            )}
          </div>
          <div className="review-density-row">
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
                aria-label="Review density opacity"
                type="range"
                min="0"
                max="100"
                value={Math.round(alpha * 100)}
                onChange={(e) => setAlpha(Number(e.target.value) / 100)}
              />
              <span>{Math.round(alpha * 100)}%</span>
            </label>
            <label>
              Contour
              <input
                aria-label="Density contour"
                type="number"
                step="0.01"
                value={contour}
                onChange={(e) => {
                  if (Number.isFinite(e.target.valueAsNumber))
                    setContour(e.target.valueAsNumber);
                }}
              />
            </label>
            <Icon
              icon={ArrowLeft}
              title="Restore display contour"
              onClick={() => setContour(data.density.isovalue)}
            />
            <span
              className="subtle"
              title="Anti-aliased display crop only; validation scores use original maps"
            >
              Display map / {data.density.downsample}
              {"\u00d7"}
            </span>
          </div>
        </section>
        <aside className="review-selection">
          <div className="section-heading">
            <h2>Further repair targets</h2>
            <span className="badge">{targetCount} targets</span>
          </div>
          <div className="target-source">
            <ShieldCheck size={14} />
            <span>Post-QC source model</span>
            <code>{data.source.model_sha256.final.slice(0, 10)}</code>
          </div>
          <div className="range-selection">
            <label>
              Chain
              <select
                aria-label="Selection chain"
                value={chain}
                onChange={(e) => {
                  setChain(e.target.value);
                  setSequenceOffset(0);
                }}
              >
                {[...new Set(finalResidues.map((r) => r.chain))].map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>
            <label>
              From
              <input
                aria-label="Range start"
                type="number"
                step="1"
                value={start}
                onChange={(e) => setStart(e.target.value)}
              />
            </label>
            <label>
              To
              <input
                aria-label="Range end"
                type="number"
                step="1"
                value={end}
                onChange={(e) => setEnd(e.target.value)}
              />
            </label>
            <Icon
              icon={Plus}
              title="Add residue range"
              disabled={
                start === "" || end === "" || Number(end) < Number(start)
              }
              onClick={() => {
                const targets = finalResidues.filter(
                  (r) =>
                    r.chain === chain &&
                    r.seq >= Number(start) &&
                    r.seq <= Number(end),
                );
                if (!targets.length) {
                  setError("No Post-QC residues in this range.");
                  return;
                }
                apply(targets.map((r) => r.key));
                viewer.current?.focus({
                  chain,
                  start: Number(start),
                  end: Number(end),
                });
              }}
            />
          </div>
          <div className="selection-controls">
            <label>
              Selection
              <select
                aria-label="Selection operation"
                value={operation}
                onChange={(e) => setOperation(e.target.value)}
              >
                <option value="add">Add</option>
                <option value="replace">Replace</option>
                <option value="remove">Remove</option>
              </select>
            </label>
            <Icon
              icon={Trash2}
              title="Clear selected residues"
              disabled={!selected.length && !issueIds.length}
              onClick={() => {
                setSelected([]);
                setIssueIds([]);
                setIssuesConfirmed(false);
                setSaved(null);
              }}
            />
          </div>
          <div className="selected-residue-list">
            {selectedIssues.map((r) => (
              <button
                key={r.id}
                title="Remove unresolved issue"
                onClick={() => toggleIssue(r.id)}
              >
                S{r.stage} {r.chain}:{r.start}
                {r.end !== r.start ? "\u2013" + r.end : ""}
                {r.missing_keys.length ? " / gap" : ""}
                <X size={11} />
              </button>
            ))}
            {selectedResidues.length ? (
              selectedResidues.map((r) => (
                <button
                  key={r.key}
                  title={`Remove ${label(r)} from targets`}
                  onClick={() => apply([r.key], "remove")}
                >
                  {label(r)}
                  <X size={11} />
                </button>
              ))
            ) : !selectedIssues.length ? (
              <div className="empty-target">
                <SquareMousePointer size={23} />
                <span>No target selected</span>
              </div>
            ) : null}
          </div>
          <div className="inspected-metrics">
            <h3>
              {inspected
                ? `${label(inspected)} ${inspected.name}`
                : "Residue evidence"}
            </h3>
            {inspected ? (
              <table>
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Initial</th>
                    <th>Post-QC</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Q-score</td>
                    <td>{fmt(before?.q)}</td>
                    <td>{fmt(after?.q)}</td>
                  </tr>
                  <tr>
                    <td>Rama outlier records</td>
                    <td>{before ? before.rama.length : "N/A"}</td>
                    <td>{after ? after.rama.length : "N/A"}</td>
                  </tr>
                  <tr>
                    <td>Rotamer outlier records</td>
                    <td>{before ? before.rotamer.length : "N/A"}</td>
                    <td>{after ? after.rotamer.length : "N/A"}</td>
                  </tr>
                  <tr>
                    <td>Max Probe overlap ({"\u00c5"})</td>
                    <td>{fmt(before?.max_overlap_A)}</td>
                    <td>{fmt(after?.max_overlap_A)}</td>
                  </tr>
                </tbody>
              </table>
            ) : (
              <span className="subtle">No residue inspected</span>
            )}
            {inspectedCurrent?.clashes.length > 0 && (
              <details className="contact-detail">
                <summary>
                  Clash contacts ({inspectedCurrent.clashes.length})
                </summary>
                {inspectedCurrent.clashes.map((c, i) => (
                  <div key={i}>
                    <span>
                      {c.key} {c.atom}
                      <br />
                      {c.target} {c.target_atom}
                    </span>
                    <strong>
                      {fmt(c.overlap_A)} {"\u00c5"}
                    </strong>
                  </div>
                ))}
              </details>
            )}
          </div>
          <label className="review-note">
            Expert note
            <textarea
              aria-label="Expert note"
              rows="3"
              maxLength="5000"
              value={note}
              onChange={(e) => {
                setNote(e.target.value);
                setSaved(null);
              }}
            />
          </label>
          <div className="attempt-request">
            <label>
              Extra attempts (request total)
              <input
                aria-label="Requested extra attempts"
                type="number"
                min="1"
                max="20"
                step="1"
                value={attempts}
                onChange={(e) => {
                  setAttempts(e.target.valueAsNumber);
                  setSaved(null);
                }}
              />
            </label>
            <span className="subtle">Approval pending / original QC</span>
          </div>
          {error && (
            <div className="review-error" role="alert">
              {error}
            </div>
          )}
          {saved ? (
            <div className="saved-review">
              <Check size={15} />
              <span>{saved.id} / awaiting review</span>
              <a
                aria-label="Download expert request package"
                href={`/api/review-requests/${saved.id}/archive`}
                title="Download request package"
              >
                <Download size={17} />
              </a>
            </div>
          ) : (
            <button
              className="button primary submit-review"
              disabled={
                !targetCount ||
                (issueIds.length > 0 && !issuesConfirmed) ||
                saving ||
                !Number.isInteger(attempts) ||
                attempts < 1 ||
                attempts > 20
              }
              onClick={submit}
            >
              {saving ? (
                <Loader2 className="spin" size={16} />
              ) : (
                <Send size={16} />
              )}
              Submit expert request
            </button>
          )}
          <div className="review-compute-status">
            <span className="status-dot amber" />
            Local inbox only / compute disconnected
          </div>
        </aside>
      </div>
      <UnresolvedIssues
        catalog={review.unresolved}
        selected={issueIds}
        confirmed={issuesConfirmed}
        onConfirm={(value) => {
          setIssuesConfirmed(value);
          setSaved(null);
        }}
        onToggle={toggleIssue}
        onFocus={(r) => {
          setRole("final");
          const residue = finalResidues.find(
            (x) => x.key === r.present_keys[0],
          );
          if (residue) inspect(residue);
          viewer.current?.focus({ chain: r.chain, start: r.start, end: r.end });
        }}
      />
      <section className="review-sequence-section">
        <div className="section-heading">
          <h2>Chain {chain} / residue Q-score</h2>
          <div className="sequence-actions">
            <span>{chainResidues.length} modeled residues</span>
            <Icon
              icon={ArrowLeft}
              title="Previous sequence window"
              disabled={!sequenceOffset}
              onClick={() =>
                setSequenceOffset(Math.max(0, sequenceOffset - 48))
              }
            />
            <Icon
              icon={ArrowRight}
              title="Next sequence window"
              disabled={sequenceOffset + 64 >= chainResidues.length}
              onClick={() => setSequenceOffset(sequenceOffset + 48)}
            />
          </div>
        </div>
        <ResidueProfile
          residues={chainResidues}
          selected={selectedSet}
          onPick={(r) => {
            inspect(r, true);
            if (tool === "select") apply([r.key]);
          }}
        />
        <div className="sequence-strip" aria-label="Residue sequence selection">
          {sequence.map((r) => (
            <button
              key={r.key}
              className={`${selectedSet.has(r.key) ? "selected" : ""} ${inspected?.key === r.key ? "inspected" : ""}`}
              aria-label={`Select residue ${label(r)} ${r.name}`}
              aria-pressed={selectedSet.has(r.key)}
              title={`${label(r)} ${r.name}; Q ${fmt(r.q)}`}
              onPointerDown={(e) => beginDrag(r, e)}
              onPointerEnter={() => extendDrag(r)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  pickSequence(r);
                }
              }}
            >
              <span>
                {r.seq}
                {r.icode}
              </span>
              <strong>{r.code}</strong>
              <i
                style={{
                  background:
                    r.q == null
                      ? "#abb4bc"
                      : r.q < 0.4
                        ? "#568eb7"
                        : r.q > 0.6
                          ? "#bb566b"
                          : "#d8c9ca",
                }}
              />
              {r.rama.length || r.rotamer.length || r.clashes.length ? (
                <b />
              ) : null}
            </button>
          ))}
        </div>
      </section>
      <section className="review-validation">
        <div className="section-heading">
          <h2>Validation records</h2>
          <div className="segmented">
            <button
              className={plot === "residues" ? "active" : ""}
              onClick={() => setPlot("residues")}
            >
              Residues
            </button>
            <button
              className={plot === "rama" ? "active" : ""}
              onClick={() => setPlot("rama")}
            >
              Ramachandran
            </button>
          </div>
        </div>
        <div className="validation-counts">
          {[
            ["rama", "Ramachandran", validation.ramalyze.records.length],
            ["rotamer", "Rotamer", validation.rotalyze.records.length],
            ["clash", "Clash contacts", validation.clashscore.records.length],
          ].map(([id, name, count]) => (
            <button
              key={id}
              className={filter === id ? "active" : ""}
              onClick={() => {
                setFilter(id);
                setColor(id);
              }}
            >
              <span>{name}</span>
              <strong>{count}</strong>
            </button>
          ))}
          <button
            className={filter === "qscore" ? "active" : ""}
            onClick={() => {
              setFilter("qscore");
              setColor("qscore");
            }}
          >
            <span>
              Q-score {"\u2264"} {threshold.toFixed(2)}
            </span>
            <strong>
              {residues.filter((r) => r.q != null && r.q <= threshold).length}
            </strong>
          </button>
        </div>
        <div className="validation-filter">
          <label className="search-field">
            <Search size={14} />
            <input
              aria-label="Search validation residues"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Chain, residue or amino acid"
            />
          </label>
          <select
            aria-label="Validation filter"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="all">All residues</option>
            <option value="rama">Ramachandran outliers</option>
            <option value="rotamer">Rotamer outliers</option>
            <option value="clash">Clash contacts</option>
            <option value="qscore">Low Q-score</option>
            <option value="selected">Selected targets</option>
          </select>
          <label>
            Q cutoff
            <input
              aria-label="Q-score cutoff"
              type="number"
              min="-1"
              max="1"
              step="0.05"
              value={threshold}
              onChange={(e) => {
                if (Number.isFinite(e.target.valueAsNumber))
                  setThreshold(e.target.valueAsNumber);
              }}
            />
          </label>
          <button
            className="button secondary"
            disabled={!filtered.length}
            onClick={() => apply(filtered.map((r) => r.key))}
          >
            <Plus size={14} />
            Add filtered
          </button>
        </div>
        {plot === "rama" ? (
          <RamaPlot
            records={validation.ramalyze.records}
            onPick={(key) => {
              const r = residues.find((r) => r.key === key);
              inspect(r, true);
            }}
          />
        ) : (
          <div className="validation-table-wrap">
            <table className="validation-table">
              <thead>
                <tr>
                  <th>Target</th>
                  <th>Residue</th>
                  <th>Q-score</th>
                  <th>Rama outlier records</th>
                  <th>Rotamer outlier records</th>
                  <th>Max Probe overlap ({"\u00c5"})</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {filtered.map((r) => (
                  <tr
                    key={r.key}
                    className={inspected?.key === r.key ? "inspected" : ""}
                  >
                    <td>
                      <input
                        type="checkbox"
                        aria-label={`Target ${label(r)}`}
                        checked={selectedSet.has(r.key)}
                        disabled={!finalResidues.some((x) => x.key === r.key)}
                        onChange={(e) =>
                          apply([r.key], e.target.checked ? "add" : "remove")
                        }
                      />
                    </td>
                    <td>
                      <button
                        className="residue-link"
                        onClick={() => inspect(r, true)}
                      >
                        {label(r)}
                        <span>{r.name}</span>
                      </button>
                    </td>
                    <td>{fmt(r.q)}</td>
                    <td
                      className={r.rama.length ? "flagged" : ""}
                      title="No listed record does not establish eligibility or validation pass"
                    >
                      {r.rama.length || "Not listed"}
                    </td>
                    <td
                      className={r.rotamer.length ? "flagged" : ""}
                      title="No listed record does not establish eligibility or validation pass"
                    >
                      {r.rotamer.length || "Not listed"}
                    </td>
                    <td>{fmt(r.max_overlap_A)}</td>
                    <td>
                      <Icon
                        icon={Focus}
                        title={`Focus ${label(r)}`}
                        onClick={() => inspect(r, true)}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!filtered.length && (
              <div className="no-regions">No matching validation records</div>
            )}
          </div>
        )}
        <div className="validation-provenance">
          <Info size={14} />
          <span>
            Archived outlier records; unlisted is not a validation pass. Probe
            overlap is not a residue-level Clashscore. SMOC / local FSC are not
            available as residue tracks.
          </span>
          <a
            href="https://phenix-online.org/documentation/tutorials/molprobity.html"
            target="_blank"
            rel="noreferrer"
          >
            Phenix
          </a>
        </div>
      </section>
    </div>
  );
}

export function ReviewRequestsPage() {
  const [items, setItems] = useState(null),
    [error, setError] = useState(""),
    [open, setOpen] = useState(null);
  useEffect(() => {
    json("/api/review-requests")
      .then(setItems)
      .catch((e) => setError(e.message));
  }, []);
  return (
    <section className="review-inbox">
      <div className="page-heading">
        <div>
          <div className="eyebrow">EXPERT REVIEW</div>
          <h1>Review requests</h1>
          <p>Awaiting manual review / compute disconnected</p>
        </div>
        <a className="button secondary" href="#/examples/37IB">
          <ArrowLeft size={16} />
          Results library
        </a>
      </div>
      {error && <div className="error-banner">{error}</div>}
      {items === null ? (
        <div className="page-loading">
          <Loader2 className="spin" size={20} />
          Loading requests
        </div>
      ) : !items.length ? (
        <div className="empty-state">
          <SquareMousePointer size={30} />
          <h3>No expert requests</h3>
        </div>
      ) : (
        items.map((r) => (
          <article className="review-inbox-item" key={r.id}>
            <button
              className="review-inbox-heading"
              onClick={() => setOpen(open === r.id ? null : r.id)}
              aria-expanded={open === r.id}
            >
              <ChevronRight size={16} />
              <strong>{r.id}</strong>
              <span>
                {r.case} / {r.name}
              </span>
              <span>{r.residue_count} residues</span>
              <span className="badge">Awaiting review</span>
              <time>{new Date(r.created_at).toLocaleString()}</time>
            </button>
            {open === r.id && (
              <div className="review-inbox-details">
                <div className="section-heading">
                  <h2>Post-QC targets</h2>
                  <a
                    className="button secondary"
                    href={`/api/review-requests/${r.id}/archive`}
                  >
                    <ArrowDownToLine size={15} />
                    Request package
                  </a>
                </div>
                <div className="inbox-targets">
                  {r.residue_keys.map((k) => (
                    <code key={k}>{k}</code>
                  ))}
                  {(r.missing_residue_keys || []).map((k) => (
                    <code className="missing-target" key={k}>
                      {k} / missing
                    </code>
                  ))}
                </div>
                {r.note && <p className="request-note">{r.note}</p>}
                <dl>
                  <div>
                    <dt>Requested additional attempts</dt>
                    <dd>{r.requested_attempts} / not approved</dd>
                  </div>
                  <div>
                    <dt>QC profile</dt>
                    <dd>Inherit source run / no relaxation</dd>
                  </div>
                  <div>
                    <dt>Coordinate actions</dt>
                    <dd>{r.coordinate_actions}</dd>
                  </div>
                  <div>
                    <dt>Source SHA-256</dt>
                    <dd>
                      <code>{r.source_model_sha256}</code>
                    </dd>
                  </div>
                </dl>
                <ul>
                  {r.dispatch_blockers.map((b) => (
                    <li key={b}>{b}</li>
                  ))}
                </ul>
              </div>
            )}
          </article>
        ))
      )}
    </section>
  );
}
