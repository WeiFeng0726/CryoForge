import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { ResultWorkbench } from "./ResultWorkbench";
import { ExamplesPage, TaskWorkspace } from "./WorkspacePages";
import { Continuation, continuationCase, continuationLabel } from "./Continuation";
import {
  Activity,
  ArrowDown,
  ArrowDownToLine,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ArrowUpRight,
  Atom,
  Box,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock3,
  Columns2,
  Copy,
  Database,
  Download,
  ExternalLink,
  File,
  FileCheck2,
  FileText,
  FolderOpen,
  Info,
  Layers,
  Link2,
  ListChecks,
  Loader2,
  Maximize2,
  Menu,
  MoreHorizontal,
  Plus,
  RefreshCw,
  RotateCcw,
  RotateCw,
  Scan,
  Search,
  Settings2,
  ShieldCheck,
  SlidersHorizontal,
  TriangleAlert,
  Upload,
  X,
  XCircle,
  Camera,
} from "lucide-react";

const METRICS = {
  qscore: { label: "Q-score", digits: 3 },
  smoc: { label: "SMOC", digits: 3 },
  fsc: { label: "Local map-model FSC", digits: 3 },
  molprobity: { label: "MolProbity", digits: 3 },
  clash: { label: "Clashscore", digits: 2 },
  rama: { label: "Ramachandran outliers", digits: 2 },
};
const fmt = (v, d = 3) => (v == null ? "N/A" : v.toFixed(d));
const size = (b) =>
  b >= 1 << 20
    ? `${(b / (1 << 20)).toFixed(1)} MB`
    : `${Math.ceil(b / 1024)} KB`;
const regionName = (r) =>
  `${r.chain}:${r.start}${r.end !== r.start ? "\u2013" + r.end : ""}`;
const kindLabel = {
  completion: "Completion",
  backbone: "Backbone",
  sidechain: "Side chain",
};
const statusLabel = {
  local_queued: "Queued locally",
  local_running: "Running locally",
  technical_hold: "Technical hold",
  awaiting_worker: "Awaiting compute",
  cancelled: "Cancelled",
  completed: "Completed",
};

async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok)
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Request could not be completed.",
    );
  return data;
}

function IconButton({
  icon: Icon,
  label,
  onClick,
  active = false,
  disabled = false,
  ...rest
}) {
  return (
    <button
      className={`icon-button ${active ? "active" : ""}`}
      aria-label={label}
      title={label}
      onClick={onClick}
      disabled={disabled}
      {...rest}
    >
      <Icon size={17} strokeWidth={1.7} />
    </button>
  );
}
function Badge({ children, type = "neutral" }) {
  return (
    <span className={`badge ${type}`}>
      {type === "success" && <Check size={11} />} {children}
    </span>
  );
}
function Empty({ icon: Icon = FolderOpen, title, children, action }) {
  return (
    <div className="empty-state">
      <Icon size={30} strokeWidth={1.3} />
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

function Sidebar({ examples, jobs, path, navigate, open, onClose, local }) {
  return (
    <>
      <div className={`mobile-scrim ${open ? "open" : ""}`} onClick={onClose} />
      <aside className={`sidebar wb-simple-nav ${open ? "open" : ""}`}>
        <a className="brand" href="#/submit" onClick={onClose}>
          <span className="brand-symbol">
            <Atom size={27} strokeWidth={1.5} />
          </span>
          <span>
            CryoForge<span className="brand-caption">CRYO-EM MODEL REPAIR</span>
          </span>
        </a>
        <div className="workspace-label">
          <span className="workspace-avatar">
            <Box size={15} />
          </span>
          <span>Model repair workspace</span>
        </div>
        <div className="nav-label">Workspace</div>
        <nav className="main-nav">
          <button
            className={path.startsWith("/submit") ? "selected" : ""}
            onClick={() => {
              navigate("/submit");
              onClose();
            }}
          >
            <Plus size={17} />
            Submit repair
          </button>
          <button
            className={
              path.startsWith("/jobs") ||
              path.startsWith("/job/") ||
              path.startsWith("/reviews")
                ? "selected"
                : ""
            }
            onClick={() => {
              navigate("/jobs");
              onClose();
            }}
          >
            <ListChecks size={17} />
            My tasks
          </button>
          <button
            className={path.startsWith("/examples") ? "selected" : ""}
            onClick={() => {
              navigate("/examples");
              onClose();
            }}
          >
            <Box size={17} />
            Examples<span className="nav-count">{examples.length}</span>
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="worker-status">
            <span className="status-dot amber" />
            <div>
              <strong>{local ? "Local worker" : "Worker disconnected"}</strong>
              <span>{local ? "Workstation validation" : "Local preview · No compute dispatch"}</span>
            </div>
            <Info size={14} />
          </div>
          <div className="sidebar-version">
            <span>CryoForge Web</span>
            <span>Preview</span>
          </div>
        </div>
      </aside>
    </>
  );
}

function MetricStrip({ metrics, onDetails }) {
  return (
    <section className="metric-summary" aria-label="Quality metrics">
      <div className="summary-heading">
        <h2>Quality summary</h2>
        <button className="text-button" onClick={onDetails}>
          All metrics <ArrowUpRight size={13} />
        </button>
      </div>
      <div
        className="metrics-grid"
        style={{ "--metric-count": metrics.length }}
      >
        {metrics.map((m) => {
          const config = METRICS[m.key];
          const delta = m.final - m.initial;
          const good = m.higher_better ? delta > 0 : delta < 0;
          return (
            <div
              className="metric-item"
              key={m.key}
              title={`${m.scope}${m.n ? `; n = ${m.n}` : ""}. ${m.higher_better ? "Higher" : "Lower"} is better.`}
            >
              <div className="metric-name">
                {config.label}
                <span>
                  {m.higher_better ? (
                    <ArrowUp size={12} />
                  ) : (
                    <ArrowDown size={12} />
                  )}
                </span>
              </div>
              <div className="metric-value">
                <span>
                  {fmt(m.initial, config.digits)}
                  {m.unit === "%" ? "%" : ""}
                </span>
                <ArrowRight size={15} />
                <strong>
                  {fmt(m.final, config.digits)}
                  {m.unit === "%" ? "%" : ""}
                </strong>
              </div>
              <div className="metric-meta">
                <span className={`metric-delta ${good ? "good" : "bad"}`}>
                  {delta >= 0 ? "+" : "\u2212"}
                  {fmt(Math.abs(delta), config.digits)}
                </span>
                <span>
                  {m.n
                    ? `${m.n} paired ${m.key === "fsc" ? "windows" : "residues"}`
                    : "Whole model"}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function MolecularCanvas({
  data,
  mode,
  style,
  color,
  density,
  alpha,
  contour,
  selection,
  onPick,
  onViewer,
  onReady,
  className = "",
}) {
  const container = useRef(null);
  const engine = useRef(null);
  const pickHandler = useRef(onPick);
  pickHandler.current = onPick;
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    let viewer;
    const offlineModule = window.cryoViewerModule;
    (offlineModule ? import(/* @vite-ignore */ offlineModule) : import("./molecular-viewer"))
      .then(async ({ MolecularViewer }) => {
        if (!live) return;
        viewer = new MolecularViewer(
          container.current,
          () => {
            if (live) {
              setReady(true);
              onViewer?.(viewer);
              onReady?.();
            }
          },
          (e) => setError(String(e)),
        );
        engine.current = viewer;
        viewer.onPick = (pick) => pickHandler.current?.(pick);
        await viewer.load(data, mode, style, color);
      })
      .catch((e) => {
        if (live) {
          setError(e.message || "Structure could not be loaded.");
          console.error(e);
        }
      });
    return () => {
      live = false;
      viewer?.dispose();
      onViewer?.(null);
    };
  }, [data.id]);
  useEffect(() => {
    if (ready) engine.current.setMode(mode);
  }, [mode, ready]);
  useEffect(() => {
    if (ready) {
      const v = engine.current;
      v.queue = v.queue
        .then(() => v.setRepresentation(style, color))
        .catch((e) => console.error(e));
    }
  }, [style, color, ready]);
  useEffect(() => {
    if (ready) {
      const v = engine.current;
      v.queue = v.queue
        .then(() => v.setDensity(density, alpha, contour))
        .catch((e) => {
          setError("Density could not be loaded: " + e.message);
        });
    }
  }, [density, alpha, contour, ready]);
  useEffect(() => {
    if (ready) engine.current.selectResidues(selection || []);
  }, [selection, ready]);
  return (
    <div
      className={`molecular-canvas ${className}`}
      ref={container}
      data-ready={ready ? "true" : "false"}
    >
      {!ready && !error && (
        <div className="canvas-loading">
          <Loader2 className="spin" size={24} />
          <span>Loading {data.id}</span>
        </div>
      )}
      {error && (
        <div className="canvas-error">
          <TriangleAlert size={22} />
          <strong>Structure unavailable</strong>
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}

function StructureWorkspace({ data, selected, onSelect, onToast }) {
  const [mode, setMode] = useState("compare");
  const [style, setStyle] = useState("cartoon");
  const [color, setColor] = useState("repair");
  const [density, setDensity] = useState(Boolean(data.density));
  const [alpha, setAlpha] = useState(0.3);
  const [linked, setLinked] = useState(true);
  const [regionFilter, setRegionFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [isReady, setIsReady] = useState(false);
  const viewer = useRef(null),
    second = useRef(null),
    active = useRef("left"),
    frame = useRef(null);
  const register = useCallback((v) => {
    viewer.current = v;
  }, []);
  const registerSecond = useCallback((v) => {
    second.current = v;
  }, []);
  const ready = useCallback(() => setIsReady(true), []);
  const filtered = data.regions.filter(
    (r) =>
      (regionFilter === "all" || r.kind === regionFilter) &&
      regionName(r).toLowerCase().includes(query.toLowerCase()),
  );
  useEffect(() => {
    if (selected) viewer.current?.focus(selected);
    second.current?.focus(selected);
  }, [selected]);
  useEffect(() => {
    if (mode !== "compare" || !linked) return;
    let last = "";
    const interval = setInterval(() => {
      const from = active.current === "left" ? viewer.current : second.current;
      const to = active.current === "left" ? second.current : viewer.current;
      const snap = from?.snapshot();
      if (!snap || !to) return;
      const serialized = JSON.stringify(snap);
      if (last !== serialized) {
        to.sync(snap);
        last = serialized;
      }
    }, 80);
    return () => clearInterval(interval);
  }, [mode, linked]);
  const reset = () => {
    onSelect(null);
    viewer.current?.reset();
    second.current?.reset();
  };
  const downloadCSV = () => {
    const lines = [
      "chain,start,end,edited_residues,added_residues,q_initial,q_postqc,paired_residues,comparison_scope",
      ...data.regions.map((r) =>
        [
          r.chain,
          r.start,
          r.end,
          r.count,
          r.added,
          r.q_initial ?? "",
          r.q_final ?? "",
          r.paired_n,
          r.q_scope,
        ].join(","),
      ),
    ];
    const url = URL.createObjectURL(
      new Blob([lines.join("\n")], { type: "text/csv" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = `${data.id}_repair_regions.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <div className="analysis-grid">
      <section className="structure-tool" ref={frame}>
        <div className="tool-heading">
          <div>
            <Box size={17} />
            <h2>Structure comparison</h2>
          </div>
          <div className="tool-actions">
            <IconButton
              icon={Camera}
              label="Download structure image"
              onClick={() => viewer.current?.screenshot()}
              disabled={!isReady}
            />
            <IconButton
              icon={Maximize2}
              label="Fullscreen viewer"
              onClick={() => frame.current?.requestFullscreen?.()}
            />
          </div>
        </div>
        <div className="viewer-toolbar">
          <div className="segmented" aria-label="Model view">
            {[
              ["final", "Post-QC"],
              ["initial", "Initial"],
              ["overlay", "Overlay"],
            ].map(([value, label]) => (
              <button
                key={value}
                className={mode === value ? "active" : ""}
                onClick={() => setMode(value)}
              >
                {label}
              </button>
            ))}
            <button
              aria-label="Side-by-side comparison"
              title="Side-by-side comparison"
              className={mode === "compare" ? "active" : ""}
              onClick={() => setMode("compare")}
            >
              <Columns2 size={15} />
            </button>
          </div>
          <div className="viewer-selects">
            <label>
              <span className="sr-only">Representation</span>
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
            <IconButton icon={RotateCcw} label="Reset camera" onClick={reset} />
          </div>
        </div>
        <div className={`viewer-stage ${mode === "compare" ? "compare" : ""}`}>
          <div
            className="viewer-side"
            onPointerDown={() => {
              active.current = "left";
            }}
          >
            <MolecularCanvas
              key={data.id + "-left"}
              data={data}
              mode={mode === "compare" ? "initial" : mode}
              style={style}
              color={color}
              density={density}
              alpha={alpha}
              onViewer={register}
              onReady={ready}
            />
            <span
              className={`scene-model-label ${mode === "initial" || mode === "compare" ? "orange" : "green"}`}
            >
              <span />
              {mode === "compare" || mode === "initial"
                ? "Initial"
                : mode === "overlay"
                  ? "Initial + Post-QC"
                  : "Post-QC"}
            </span>
          </div>
          {mode === "compare" && (
            <div
              className="viewer-side"
              onPointerDown={() => {
                active.current = "right";
              }}
            >
              <MolecularCanvas
                key={data.id + "-right"}
                data={data}
                mode="final"
                style={style}
                color={color}
                density={density}
                alpha={alpha}
                onViewer={registerSecond}
                onReady={() => {
                  if (selected) second.current?.focus(selected);
                }}
              />
              <span className="scene-model-label green">
                <span />
                Post-QC
              </span>
            </div>
          )}
          <div className="canvas-tools">
            <IconButton
              icon={Scan}
              label="Fit whole structure"
              onClick={reset}
            />
            <IconButton
              icon={RotateCw}
              label="Rotate view 90 degrees"
              onClick={() => {
                viewer.current?.rotate();
                second.current?.rotate();
              }}
            />
            {mode === "compare" && (
              <IconButton
                icon={Link2}
                label="Link comparison cameras"
                active={linked}
                aria-pressed={linked}
                onClick={() => setLinked(!linked)}
              />
            )}
          </div>
          {selected && (
            <button className="selected-region-chip" onClick={reset}>
              <span />
              {regionName(selected)}
              <X size={13} />
            </button>
          )}
          <div className="scene-axis" aria-hidden="true">
            <span className="axis-y">Y</span>
            <span className="axis-x">X</span>
            <span className="axis-z">Z</span>
          </div>
        </div>
        <div className="viewer-bottom">
          <div className="legend-items">
            {color === "repair" ? (
              <>
                <span>
                  <i className="legend-line gray" />
                  Unchanged
                </span>
                <span>
                  <i className="legend-line green" />
                  Post-QC repair
                </span>
                {(mode === "initial" ||
                  mode === "overlay" ||
                  mode === "compare") && (
                  <span>
                    <i className="legend-line orange" />
                    Initial
                  </span>
                )}
              </>
            ) : (
              <>
                <span>Q-score</span>
                <span className="q-legend" />
                <span>0.2</span>
                <span>0.8</span>
              </>
            )}
          </div>
          <select
            aria-label="Coloring"
            value={color}
            onChange={(e) => setColor(e.target.value)}
          >
            <option value="repair">Repair sites</option>
            <option value="qscore">Residue Q-score</option>
          </select>
        </div>
        <div className="density-bar">
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={density}
              onChange={(e) => setDensity(e.target.checked)}
              disabled={!data.density}
            />
            <Layers size={15} />
            Experimental density
          </label>
          {data.density ? (
            <>
              <label className={`opacity-control ${density ? "" : "muted"}`}>
                <span>Opacity</span>
                <input
                  aria-label="Density opacity"
                  type="range"
                  min="10"
                  max="100"
                  value={Math.round(alpha * 100)}
                  disabled={!density}
                  onChange={(e) => setAlpha(Number(e.target.value) / 100)}
                />
                <span>{Math.round(alpha * 100)}%</span>
              </label>
              <span
                className="density-note"
                title="Downsampled display map; source coordinates and QC metrics are unchanged."
              >
                Display map <Info size={12} />
              </span>
            </>
          ) : (
            <span className="density-note">Not packaged for this example</span>
          )}
        </div>
      </section>
      <section className="region-section">
        <div className="section-heading">
          <h2>
            Repair regions <span>{data.regions.length}</span>
          </h2>
          <IconButton
            icon={ArrowDownToLine}
            label="Download region table"
            onClick={downloadCSV}
          />
        </div>
        <div className="region-search">
          <Search size={15} />
          <input
            aria-label="Search repair region"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Chain or residue"
          />
          <select
            aria-label="Filter region category"
            value={regionFilter}
            onChange={(e) => setRegionFilter(e.target.value)}
          >
            <option value="all">All types</option>
            <option value="completion">Completion</option>
            <option value="backbone">Backbone</option>
            <option value="sidechain">Side chain</option>
          </select>
        </div>
        <div className="region-columns">
          <span>REGION / CHANGE</span>
          <span>REGION Q-SCORE</span>
        </div>
        <div className="region-list" role="listbox" aria-label="Repair regions">
          {filtered.map((r) => (
            <button
              key={r.id}
              role="option"
              aria-selected={selected?.id === r.id}
              className={`region-row ${selected?.id === r.id ? "selected" : ""}`}
              onClick={() => onSelect(selected?.id === r.id ? null : r)}
            >
              <span className={`region-type-icon ${r.kind}`}>
                {r.kind === "completion" ? (
                  <Plus size={14} />
                ) : r.kind === "backbone" ? (
                  <Activity size={14} />
                ) : (
                  <Atom size={14} />
                )}
              </span>
              <span className="region-row-info">
                <strong>{regionName(r)}</strong>
                <span>
                  {kindLabel[r.kind]}
                  <b>{"\u00b7"}</b>
                  {r.count} {r.count === 1 ? "residue" : "residues"}
                </span>
              </span>
              <span className="region-q">
                <span>
                  {fmt(r.q_initial, 2)} <ArrowRight size={12} />{" "}
                  <strong
                    className={
                      r.q_final != null && r.q_final < r.q_initial ? "bad" : ""
                    }
                  >
                    {fmt(r.q_final, 2)}
                  </strong>
                </span>
                <small>
                  {r.paired_n ? `n = ${r.paired_n}` : "No initial pair"}
                </small>
              </span>
            </button>
          ))}
          {!filtered.length && (
            <div className="no-regions">No matching regions</div>
          )}
        </div>
        <div className="region-totals">
          <span>
            <strong>{data.edited_residues}</strong> edited residues
          </span>
          <span>
            <strong>{data.added_residues}</strong> added
          </span>
        </div>
        <div className="region-detail">
          <div className="region-detail-title">
            <span className="small-square" />
            <h3>
              {selected ? regionName(selected) : "Retained repair footprint"}
            </h3>
            {selected && (
              <button className="text-button" onClick={() => onSelect(null)}>
                Clear
              </button>
            )}
          </div>
          {selected ? (
            <dl>
              <div>
                <dt>Change category</dt>
                <dd>{kindLabel[selected.kind]}</dd>
              </div>
              <div>
                <dt>Edited residues</dt>
                <dd>{selected.count}</dd>
              </div>
              <div>
                <dt>Added residues</dt>
                <dd>{selected.added}</dd>
              </div>
              <div>
                <dt>Paired Q-score</dt>
                <dd>
                  {fmt(selected.q_initial)} <ArrowRight size={12} />{" "}
                  {fmt(selected.q_final)}
                </dd>
              </div>
            </dl>
          ) : (
            <dl>
              <div>
                <dt>Modeled residues</dt>
                <dd>
                  {data.model_residues.initial} <ArrowRight size={12} />{" "}
                  {data.model_residues.final}
                </dd>
              </div>
              <div>
                <dt>Numbering</dt>
                <dd>Runtime model</dd>
              </div>
              <div>
                <dt>Endpoint</dt>
                <dd>Final Post-QC</dd>
              </div>
            </dl>
          )}
        </div>
      </section>
    </div>
  );
}

function QualityView({ data }) {
  return (
    <section className="quality-section">
      <div className="section-heading">
        <h2>Before and after repair</h2>
        <div className="legend-items">
          <span>
            <i className="dot orange" />
            Initial
          </span>
          <span>
            <i className="dot green" />
            Post-QC
          </span>
        </div>
      </div>
      <div className="quality-grid">
        {data.metrics.map((m) => {
          const c = METRICS[m.key];
          const upper =
            Math.max(m.initial, m.final) *
              (m.key === "qscore" || m.key === "smoc" || m.key === "fsc"
                ? 0
                : 1.25) || 1;
          const max = ["qscore", "smoc", "fsc"].includes(m.key) ? 1 : upper;
          const y = (v) => 135 - (v / max) * 100;
          return (
            <div className="metric-chart" key={m.key}>
              <h3>
                {c.label}{" "}
                {m.higher_better ? (
                  <ArrowUp size={14} />
                ) : (
                  <ArrowDown size={14} />
                )}
              </h3>
              <span className="chart-scope">
                {m.scope}
                {m.n ? ` \u00b7 n = ${m.n}` : ""}
              </span>
              <svg
                viewBox="0 0 300 183"
                role="img"
                aria-label={`${c.label}: ${m.initial} to ${m.final}`}
              >
                {[0, 0.5, 1].map((t) => (
                  <g key={t}>
                    <line
                      x1="35"
                      x2="280"
                      y1={135 - t * 100}
                      y2={135 - t * 100}
                      stroke="#e8ede9"
                    />
                    <text
                      x="22"
                      y={139 - t * 100}
                      textAnchor="end"
                      fill="#8b9690"
                      fontSize="10"
                    >
                      {fmt(t * max, t === 0 ? 0 : 1)}
                    </text>
                  </g>
                ))}
                <path
                  d={`M 90 ${y(m.initial)} L 230 ${y(m.final)}`}
                  fill="none"
                  stroke="#a6b4ac"
                  strokeWidth="2"
                />
                <circle
                  cx="90"
                  cy={y(m.initial)}
                  r="5"
                  fill="#d58748"
                  stroke="white"
                  strokeWidth="2"
                />
                <path
                  d={`M230 ${y(m.final) - 6} l6 6 -6 6 -6 -6 Z`}
                  fill="#168363"
                  stroke="white"
                  strokeWidth="1"
                />
                <text
                  x="90"
                  y={y(m.initial) - 13}
                  textAnchor="middle"
                  fontSize="13"
                  fill="#bd763d"
                >
                  {fmt(m.initial, c.digits)}
                </text>
                <text
                  x="230"
                  y={y(m.final) - 13}
                  textAnchor="middle"
                  fontSize="13"
                  fill="#167450"
                >
                  {fmt(m.final, c.digits)}
                </text>
                <text
                  x="90"
                  y="163"
                  textAnchor="middle"
                  fontSize="12"
                  fill="#66776d"
                >
                  Initial
                </text>
                <text
                  x="230"
                  y="163"
                  textAnchor="middle"
                  fontSize="12"
                  fill="#66776d"
                >
                  Post-QC
                </text>
              </svg>
            </div>
          );
        })}
      </div>
      <div className="scope-note">
        <Info size={16} />
        <span>
          Metric populations are shown separately. Missing scores are N/A; no
          normalization or inverted scores.
        </span>
      </div>
    </section>
  );
}

function FilesView({ data, onToast }) {
  const files = [
    {
      label: "Post-QC model",
      name: data.models.final,
      kind: "mmCIF",
      icon: Box,
    },
    {
      label: "Initial model",
      name: data.models.initial,
      kind: data.models.initial.endsWith(".pdb") ? "PDB" : "mmCIF",
      icon: Box,
    },
    {
      label: "Repair regions",
      name: `/cases/${data.id}/repair_regions.csv`,
      kind: "CSV",
      icon: ListChecks,
    },
    {
      label: "Quality metrics",
      name: `/cases/${data.id}/metrics.json`,
      kind: "JSON",
      icon: Activity,
    },
    {
      label: "Source provenance",
      name: `/cases/${data.id}/provenance.json`,
      kind: "JSON",
      icon: ShieldCheck,
    },
    {
      label: "Static report",
      name: `/cases/${data.id}/report.html`,
      kind: "HTML",
      icon: FileText,
    },
    {
      label: "ChimeraX session commands",
      name: `/cases/${data.id}/open_in_chimerax.cxc`,
      kind: "CXC",
      icon: FileText,
    },
    {
      label: "ChimeraX / Coot preview bundle",
      name: `/api/examples/${data.id}/desktop-tools`,
      kind: "ZIP",
      icon: Download,
    },
    {
      label: "Original full-resolution density",
      name: `/api/examples/${data.id}/native-map`,
      kind: "MRC",
      icon: Layers,
    },
    ...(data.density
      ? [
          {
            label: "Display density",
            name: data.density.url,
            kind: "MRC",
            icon: Layers,
          },
        ]
      : []),
  ];
  return (
    <div className="files-layout">
      <section>
        <div className="section-heading">
          <h2>Result files</h2>
          <span>{files.length} files</span>
        </div>
        <div className="file-list">
          {files.map((f) => (
            <a key={f.label} className="result-file" href={f.name} download>
              <span className="file-icon">
                <f.icon size={19} />
              </span>
              <span>
                <strong>{f.label}</strong>
                <small>{f.name.split("/").pop()}</small>
              </span>
              <Badge>{f.kind}</Badge>
              <ArrowDownToLine size={17} />
            </a>
          ))}
        </div>
      </section>
      <section className="provenance-section">
        <div className="section-heading">
          <h2>Provenance</h2>
          <ShieldCheck size={17} />
        </div>
        <dl>
          <div>
            <dt>Pipeline</dt>
            <dd>{data.pipeline}</dd>
          </div>
          <div>
            <dt>Result source</dt>
            <dd>Archived example</dd>
          </div>
          <div>
            <dt>Gold used at runtime</dt>
            <dd>No</dd>
          </div>
          <div>
            <dt>Metric source</dt>
            <dd>{data.source.metric_source}</dd>
          </div>
          <div>
            <dt>Region numbering</dt>
            <dd>Runtime model</dd>
          </div>
          {data.density && (
            <div>
              <dt>Density preview</dt>
              <dd>
                {data.density.downsample}
                {"\u00d7"} downsampled
              </dd>
            </div>
          )}
        </dl>
        <h3>Model SHA-256</h3>
        {Object.entries(data.source.model_sha256).map(([role, hash]) => (
          <div className="hash-record" key={role}>
            <span>
              {role === "final" ? "Post-QC" : "Initial"}
              <IconButton
                icon={Copy}
                label={`Copy ${role} model hash`}
                onClick={() => {
                  navigator.clipboard.writeText(hash);
                  onToast("Model hash copied.");
                }}
              />
            </span>
            <code>{hash}</code>
          </div>
        ))}
      </section>
    </div>
  );
}

function ResultPage({ caseId, onToast, initialTab = "overview" }) {
  const [data, setData] = useState(null),
    [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    setData(null);
    setError("");
    api(`/api/examples/${caseId}`)
      .then((d) => {
        if (live) setData(d);
      })
      .catch((e) => {
        if (live) setError(e.message);
      });
    return () => {
      live = false;
    };
  }, [caseId]);
  if (error)
    return (
      <Empty icon={TriangleAlert} title="Result unavailable">
        {error}
      </Empty>
    );
  if (!data)
    return (
      <div className="page-loading">
        <Loader2 className="spin" size={22} />
        Loading result
      </div>
    );
  return (
    <ResultWorkbench
      key={`${caseId}-${initialTab}`}
      data={data}
      Canvas={MolecularCanvas}
      onToast={onToast}
      initialTab={initialTab}
    />
  );
}

const INPUTS = [
  ["model", "Initial model", ".pdb, .cif, .mmcif", "64 MB", Box],
  ["map", "Full map", ".map, .mrc, .ccp4, .gz", "2 GB", Layers],
  ["half1", "Half map 1", ".map, .mrc, .ccp4, .gz", "2 GB", Layers],
  ["half2", "Half map 2", ".map, .mrc, .ccp4, .gz", "2 GB", Layers],
  ["sequence", "Protein sequences", ".fasta, .fa, .faa", "2 MB", FileText],
];

function UploadSlot({
  role,
  label,
  accept,
  limit,
  icon: Icon,
  value,
  onUpload,
}) {
  const input = useRef(null);
  const [drag, setDrag] = useState(false);
  const choose = (file) => {
    if (file) onUpload(role, file);
  };
  return (
    <div
      className={`upload-slot ${value?.status === "ready" ? "ready" : ""} ${value?.status === "error" ? "error" : ""} ${drag ? "dragging" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        choose(e.dataTransfer.files[0]);
      }}
    >
      <div className="upload-file-icon">
        <Icon size={22} strokeWidth={1.4} />
      </div>
      <div className="upload-slot-text">
        <strong>
          {label}
          <span className="required-dot">*</span>
        </strong>
        <span>{value?.name || accept}</span>
        {value?.status === "error" && (
          <small className="bad">{value.error}</small>
        )}
        {value?.status === "uploading" && (
          <div className="upload-progress">
            <span style={{ width: value.progress + "%" }} />
          </div>
        )}
        {value?.status === "ready" && (
          <small>
            {size(value.size)} <span>{"\u00b7"}</span> Format checked
          </small>
        )}
      </div>
      <div className="upload-slot-action">
        {value?.status === "ready" ? (
          <CheckCircle2 size={19} className="good" />
        ) : value?.status === "uploading" ? (
          <span className="upload-percentage">{value.progress}%</span>
        ) : (
          <span className="upload-limit">{limit}</span>
        )}
        <button
          type="button"
          className="button subtle"
          onClick={() => input.current.click()}
          disabled={value?.status === "uploading"}
        >
          <Upload size={14} />
          {value?.status === "ready" ? "Replace" : "Choose file"}
        </button>
      </div>
      <input
        ref={input}
        className="sr-only"
        type="file"
        accept={
          role === "sequence"
            ? ".fasta,.fa,.faa,.fas"
            : role === "model"
              ? ".pdb,.cif,.mmcif"
              : ".map,.mrc,.ccp4,.gz"
        }
        onChange={(e) => {
          choose(e.target.files[0]);
          e.target.value = "";
        }}
        aria-label={label}
      />
    </div>
  );
}

function SubmitPage({ navigate, onSaved, onToast, local }) {
  const [inputMode, setInputMode] = useState("existing_model"),
    [name, setName] = useState(""),
    [resolution, setResolution] = useState(""),
    [files, setFiles] = useState({}),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const upload = (role, file) => {
    setError("");
    setFiles((old) => ({
      ...old,
      [role]: { name: file.name, status: "uploading", progress: 0 },
    }));
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/uploads/${role}`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable)
        setFiles((old) => ({
          ...old,
          [role]: {
            ...old[role],
            progress: Math.round((e.loaded / e.total) * 100),
          },
        }));
    };
    xhr.onload = () => {
      let result;
      try {
        result = JSON.parse(xhr.responseText);
      } catch {
        result = { detail: "Upload failed." };
      }
      setFiles((old) => ({
        ...old,
        [role]:
          xhr.status >= 200 && xhr.status < 300
            ? { ...result, status: "ready" }
            : {
                name: file.name,
                status: "error",
                error: result.detail || "Upload failed.",
              },
      }));
    };
    xhr.onerror = () =>
      setFiles((old) => ({
        ...old,
        [role]: {
          name: file.name,
          status: "error",
          error: "Connection lost. Select the file to retry.",
        },
      }));
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  };
  const building = inputMode === "build_from_map";
  const inputs = INPUTS.filter(([role]) => !building || role !== "model");
  const allReady = inputs.every(([role]) => files[role]?.status === "ready");
  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const result = await api("/api/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          resolution: Number(resolution),
          input_mode: inputMode,
          uploads: Object.fromEntries(
            inputs.map(([role]) => [role, files[role].id]),
          ),
        }),
      });
      onSaved();
      onToast(local ? "Task queued locally." : "Task saved. Awaiting compute connection.");
      navigate("/job/" + result.id);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">CRYOFORGE</div>
          <h1>Submit repair</h1>
          <p>
            {building ? "ModelAngelo initialization" : "Existing-model repair"}
            <span className="meta-dot" />
            Historical rescue-v1
          </p>
        </div>
        <a className="button secondary" href="#/examples">
          <Box size={15} />
          Examples
        </a>
      </div>
      <div className="wb-connection-banner">
        <Info size={16} />
        {local ? "Local workstation: input diagnostics and validation." : "Local preview: files and tasks are saved. Compute is not connected."}
      </div>
      <form
        className="submission-layout wb-submission-layout"
        onSubmit={submit}
      >
        <section className="submission-main">
          <fieldset className="input-mode-fieldset" disabled={busy}>
            <legend>Starting Point</legend>
            <div className="input-mode-options">
              {[
                ["existing_model", "Repair an existing model", "Default", Box],
                ["build_from_map", "Build from map", "ModelAngelo", Layers],
              ].map(([value, label, tag, Icon]) => (
                <label
                  key={value}
                  className={inputMode === value ? "selected" : ""}
                >
                  <input
                    type="radio"
                    name="input-mode"
                    value={value}
                    aria-label={label}
                    checked={inputMode === value}
                    onChange={() => {
                      setInputMode(value);
                      setError("");
                    }}
                  />
                  <Icon size={18} />
                  <strong>{label}</strong>
                  <span>{tag}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <div className="form-section">
            <div className="section-heading">
              <h2>
                <span className="section-number">01</span>Task details
              </h2>
            </div>
            <div className="form-fields">
              <label>
                Task name<span>*</span>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  maxLength={100}
                  required
                  placeholder="e.g. Transporter complex"
                />
              </label>
              <label>
                Map resolution<span>*</span>
                <div className="input-unit">
                  <input
                    aria-label="Map resolution"
                    type="number"
                    min="0.01"
                    max="100"
                    step="0.01"
                    value={resolution}
                    onChange={(e) => setResolution(e.target.value)}
                    placeholder="3.20"
                    required
                  />
                  <span>{"\u00c5"}</span>
                </div>
              </label>
            </div>
          </div>
          <div className="form-section">
            <div className="section-heading">
              <h2>
                <span className="section-number">02</span>Input files
              </h2>
              <span>
                {
                  inputs.filter(([role]) => files[role]?.status === "ready")
                    .length
                }{" "}
                / {inputs.length} files ready
              </span>
            </div>
            <div className="upload-list">
              {inputs.map(([role, label, accept, limit, Icon]) => (
                <UploadSlot
                  key={role}
                  role={role}
                  label={label}
                  accept={accept}
                  limit={limit}
                  icon={Icon}
                  value={files[role]}
                  onUpload={upload}
                />
              ))}
            </div>
          </div>
          {error && (
            <div className="error-banner" role="alert">
              <TriangleAlert size={17} />
              {error}
            </div>
          )}
          <div className="submit-actions">
            <button
              className="button"
              type="button"
              onClick={() => navigate("/jobs")}
            >
              Cancel
            </button>
            <button
              className="button primary"
              disabled={
                !allReady || !name.trim() || !Number(resolution) || busy
              }
              type="submit"
            >
              {busy ? (
                <Loader2 className="spin" size={16} />
              ) : (
                <Plus size={16} />
              )}
              Save task
            </button>
          </div>
        </section>
        <aside className="submission-aside">
          <div className="section-heading">
            <h2>Run settings</h2>
            <Settings2 size={16} />
          </div>
          <dl>
            <div>
              <dt>Frozen protocol</dt>
              <dd>Historical rescue-v1</dd>
            </div>
            <div>
              <dt>QC policy</dt>
              <dd>Original gates unchanged</dd>
            </div>
            <div>
              <dt>Starting model</dt>
              <dd>{building ? "ModelAngelo (pending)" : "Uploaded model"}</dd>
            </div>
            <div>
              <dt>Initial modeling</dt>
              <dd>{building ? "Requested" : "Not required"}</dd>
            </div>
            <div>
              <dt>Gold reference</dt>
              <dd>Not used at runtime</dd>
            </div>
          </dl>
          <div className="connection-notice">
            <span className="status-dot amber" />
            <strong>{local ? "Local worker" : "Worker disconnected"}</strong>
          </div>
          <p className="operational-notice">
            {local ? "Research test instance. No model is released without final QC." : "Saved tasks await a compute worker. Spatial registration, chain mapping, repair and final QC have not run."}
          </p>
          <div className="preflight-checks">
            <h3>File checks</h3>
            {[
              ...(building ? [] : ["Coordinate file format"]),
              "Map headers and grid agreement",
              "Distinct half-map files",
              "FASTA format",
            ].map((s) => (
              <span key={s}>
                <ShieldCheck size={14} />
                {s}
              </span>
            ))}
          </div>
          <div className="data-privacy">
            <ShieldCheck size={15} />
            <span>Saved in the local workspace</span>
          </div>
        </aside>
      </form>
    </>
  );
}

function JobsPage({ jobs, navigate }) {
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">WORKSPACE</div>
          <h1>My submissions</h1>
          <p>
            {jobs.length} local {jobs.length === 1 ? "task" : "tasks"}
            <span className="meta-dot" />
            Compute worker not connected
          </p>
        </div>
        <button className="button primary" onClick={() => navigate("/submit")}>
          <Plus size={16} />
          New submission
        </button>
      </div>
      <section className="jobs-section">
        <div className="section-heading">
          <h2>Tasks</h2>
          <Badge>{jobs.length}</Badge>
        </div>
        {!jobs.length ? (
          <Empty
            title="No submissions yet"
            icon={FolderOpen}
            action={
              <button className="button" onClick={() => navigate("/submit")}>
                <Plus size={15} />
                New submission
              </button>
            }
          />
        ) : (
          <div className="jobs-table">
            <div className="jobs-table-head">
              <span>TASK</span>
              <span>STATUS</span>
              <span>CREATED</span>
              <span />
            </div>
            {jobs.map((j) => (
              <button
                className="job-row"
                key={j.id}
                onClick={() => navigate("/job/" + j.id)}
              >
                <span>
                  <strong>{j.name}</strong>
                  <small>{j.id}</small>
                </span>
                <span>
                  <Badge
                    type={j.status === "cancelled" ? "neutral" : "warning"}
                  >
                    {statusLabel[j.status] || j.status}
                  </Badge>
                </span>
                <span>{new Date(j.created_at).toLocaleString()}</span>
                <ChevronRight size={16} />
              </button>
            ))}
          </div>
        )}
      </section>
    </>
  );
}

function JobPage({ id, navigate, onSaved, onToast, local }) {
  const [job, setJob] = useState(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true, timer;
    const load = async () => {
      try {
        const next = await api("/api/jobs/" + id);
        if (!active) return;
        setJob(next);
        setError("");
        if (continuationCase(id, local)) {
          if (next.continuation?.state !== "completed") timer=setTimeout(load,3000);
        } else if (local && ["local_running","local_queued"].includes(next.status)) timer=setTimeout(load,1600);
      } catch (e) {
        if(active) {
          setError(e.message);
          if (continuationCase(id, local)) timer=setTimeout(load,3000);
        }
      }
    };
    load();
    return () => {active=false; clearTimeout(timer);};
  }, [id, local]);
  const cancel = async () => {
    setBusy(true);
    try {
      setJob(await api("/api/jobs/" + id + "/cancel", { method: "POST" }));
      onSaved();
      onToast("Task cancelled. No compute was submitted.");
    } catch (e) {
      onToast(e.message);
    } finally {
      setBusy(false);
    }
  };
  if (error)
    return (
      <Empty icon={TriangleAlert} title="Task unavailable">
        {error}
      </Empty>
    );
  if (!job)
    return (
      <div className="page-loading">
        <Loader2 className="spin" />
        Loading task
      </div>
    );
  const tracked = continuationCase(job.id, local);
  const continuation = tracked ? job.continuation : null;
  const currentLabel = continuationLabel(continuation) || statusLabel[job.status] || job.status;
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">{job.id}</div>
          <h1>{job.name}</h1>
          <p>
            {job.pipeline}
            <span className="meta-dot" />
            {job.resolution.toFixed(2)} {"\u00c5"}
          </p>
        </div>
        <Badge type={continuation?.state === "completed" ? "success" : job.status === "cancelled" ? "neutral" : "warning"}>
          {currentLabel}
        </Badge>
      </div>
      <div className="job-detail-layout">
        <section>
          {tracked && <Continuation data={continuation} />}
          {!continuation && <><div className="section-heading">
            <h2>{tracked ? "Initial workstation history" : "Task progress"}</h2>
            {!continuation && ["awaiting_worker","local_queued"].includes(job.status) && (
              <button
                className="text-button danger"
                disabled={busy}
                onClick={cancel}
              >
                <X size={14} />
                Cancel task
              </button>
            )}
          </div>
          <div className="timeline">
            {job.stages.filter(s => !tracked || ["upload","format","local_diagnostics","runtime"].includes(s.id)).map((s, i) => (
              <div key={s.id} className={`timeline-step ${s.status}`}>
                <span className="timeline-marker">
                  {s.status === "completed" ? <Check size={15} /> : i + 1}
                </span>
                <div>
                  <strong>
                    {{
                      upload: "Files received",
                      format: "Format and grid checks",
                      map_registration: "Full/half-map registration",
                      model_build: "ModelAngelo initial modeling",
                      registration: "Model-map registration and chain mapping",
                      initial_qc: "Initial QC",
                      repair: "CryoForge repair",
                      qc: "Final QC",
                    }[s.id] || s.label}
                  </strong>
                  <span>
                    {s.status === "completed"
                      ? "Completed"
                      : s.status === "held" ? "Technical hold" : s.status === "running" ? "Running" : job.status === "cancelled"
                        ? "Not executed"
                        : "Not started"}
                  </span>
                </div>
                {s.status === "completed" && (
                  <CheckCircle2 size={17} className="good" />
                )}
              </div>
            ))}
          </div>
          {job.hold_reason && <p className="error-banner"><TriangleAlert size={17}/>{tracked ? "Initial hold: " : ""}{job.hold_reason}</p>}</>}
          {job.density_diagnostic && <section>
            <h3>Input diagnostics</h3>
            <p><strong>{job.density_diagnostic.atom_in_grid} / {job.density_diagnostic.atom_total}</strong> atoms in grid · <strong>{job.density_diagnostic.residue_count}</strong> residues</p>
            {job.initial_validation && <div className="source-checks">
              {Object.entries({
                "Initial Q-score":job.initial_validation.mapq?.average_q_score,
                "Initial clashscore":job.initial_validation.phenix?.clashscore,
                "Initial Ramachandran outliers (%)":job.initial_validation.phenix?.rama_outlier_pct,
                "Initial rotamer outliers (%)":job.initial_validation.phenix?.rotamer_outlier_pct,
              }).filter(([,v])=>v!=null).map(([k,v])=><span key={k}>{k}<strong>{fmt(v)}</strong></span>)}
            </div>}
            {(tracked || job.status === "technical_hold") && <p><a href={`/api/jobs/${job.id}/diagnostics/residues`}>Residue density table</a>{job.phenix_complete && <> · <a href={`/api/jobs/${job.id}/diagnostics/phenix`}>Phenix validation</a></>}{job.mapq_complete && <> · <a href={`/api/jobs/${job.id}/diagnostics/qscore`}>Residue Q-scores</a></>}</p>}
          </section>}
          {job.receipt_available && <p><a href={`/api/jobs/${job.id}/diagnostics/receipt`}>Execution receipt</a></p>}
          <div className="section-heading log-heading">
            <h2>{continuation ? "Initial workstation log" : "Task log"}</h2>
            <FileText size={16} />
          </div>
          <div className="activity-list">
            {job.events.map((e, i) => (
              <div key={i}>
                <time>{new Date(e.time).toLocaleTimeString("en-GB")}</time>
                <span>{e.message}</span>
              </div>
            ))}
          </div>
        </section>
        <aside>
          <div className="section-heading">
            <h2>Input files</h2>
            <Badge>{Object.keys(job.inputs).length}</Badge>
          </div>
          <div className="job-inputs">
            {INPUTS.filter(([role]) => job.inputs[role]).map(
              ([role, label, , , Icon]) => (
                <div key={role}>
                  <Icon size={17} />
                  <span>
                    <strong>{label}</strong>
                    <small>{job.inputs[role].name}</small>
                  </span>
                  <span>{size(job.inputs[role].size)}</span>
                </div>
              ),
            )}
          </div>
          <div className="connection-notice">
            <Clock3 size={16} />
            <strong>
              {job.status === "cancelled"
                ? "Cancelled before compute"
                : continuationLabel(continuation) || statusLabel[job.status] || "Awaiting compute"}
            </strong>
          </div>
          <div className="source-checks">
            <span>
              Starting point
              <strong>
                {job.input_mode === "build_from_map"
                  ? "Build from map"
                  : "Uploaded model"}
              </strong>
            </span>
            <span>
              Initial modeling
              <strong>
                {job.model_build_required ? "Not started" : "Not required"}
              </strong>
            </span>
            {!tracked && <><span>
              Coordinate actions<strong>0</strong>
            </span>
            <span>
              Spatial registration<strong>Not checked</strong>
            </span>
            <span>
              Chain mapping<strong>Not checked</strong>
            </span>
            <span>
              Repair results<strong>Not generated</strong>
            </span></>}
          </div>
        </aside>
      </div>
    </>
  );
}

export default function App() {
  const [local,setLocal] = useState(false);
  const [path, setPath] = useState(window.location.hash.slice(1) || "/submit");
  const [examples, setExamples] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [sidebar, setSidebar] = useState(false),
    [toast, setToast] = useState(""),
    [apiError, setApiError] = useState("");
  const timer = useRef(null);
  const navigate = useCallback((path) => {
    window.location.hash = path;
  }, []);
  const onToast = useCallback((text) => {
    setToast(text);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setToast(""), 4000);
  }, []);
  const refreshJobs = useCallback(
    () =>
      api("/api/jobs")
        .then(setJobs)
        .catch((e) => setApiError(e.message)),
    [],
  );
  useEffect(() => {
    Promise.all([api("/api/examples"), api("/api/jobs"), api("/api/health")])
      .then(([e, j, h]) => {
        setLocal(h.mode==="local-workstation");
        setExamples(e);
        setJobs(j);
      })
      .catch((e) => setApiError(e.message));
    const listener = () => {
      setPath(window.location.hash.slice(1) || "/submit");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", listener);
    return () => window.removeEventListener("hashchange", listener);
  }, []);
  const caseId = path.startsWith("/examples/") ? path.split("/")[2] : "37IB";
  useEffect(()=>{
    if(!local || !path.startsWith("/jobs")) return;
    refreshJobs();
    const tick=setInterval(refreshJobs,3000);
    return ()=>clearInterval(tick);
  },[local,path,refreshJobs]);
  const section = path.startsWith("/submit")
    ? "Submit repair"
    : path.startsWith("/job/")
      ? "Task details"
      : path.startsWith("/jobs")
        ? "My tasks"
        : path.startsWith("/reviews")
          ? "My tasks"
          : "Examples";
  return (
    <div className="app-shell">
      <Sidebar
        local={local}
        examples={examples}
        jobs={jobs}
        path={path}
        navigate={navigate}
        open={sidebar}
        onClose={() => setSidebar(false)}
      />
      <main className="main-shell">
        <header className="topbar">
          <div className="breadcrumbs">
            <IconButton
              icon={Menu}
              label="Open navigation"
              className="mobile-menu icon-button"
              onClick={() => setSidebar(true)}
            />
            <span>Workspace</span>
            <ChevronRight size={13} />
            <span>{section}</span>
            {path.startsWith("/examples/") && (
              <>
                <ChevronRight size={13} />
                <strong>{caseId}</strong>
              </>
            )}
          </div>
          <div className="topbar-right">
            <span className="wb-topbar-status">
              <span className="status-dot amber" />
              {local ? "Local workstation · Validation worker" : "Local preview · Worker disconnected"}
            </span>
          </div>
        </header>
        <div className="page-content">
          {apiError && (
            <div className="error-banner">
              <TriangleAlert size={17} />
              {apiError}
              <button
                className="text-button"
                onClick={() => window.location.reload()}
              >
                Reload
              </button>
            </div>
          )}
          {path.startsWith("/submit") ? (
            <SubmitPage
              local={local}
              navigate={navigate}
              onSaved={refreshJobs}
              onToast={onToast}
            />
          ) : path.startsWith("/job/") ? (
            <JobPage
              key={path.split("/")[2]}
              local={local}
              id={path.split("/")[2]}
              navigate={navigate}
              onSaved={refreshJobs}
              onToast={onToast}
            />
          ) : path.startsWith("/jobs") ? (
            <TaskWorkspace key="jobs" jobs={jobs} navigate={navigate} local={local} />
          ) : path.startsWith("/reviews") ? (
            <TaskWorkspace
              local={local}
              key="reviews"
              jobs={jobs}
              navigate={navigate}
              reviewTab
            />
          ) : path === "/examples" ? (
            <ExamplesPage examples={examples} />
          ) : (
            <ResultPage
              key={caseId}
              caseId={caseId}
              onToast={onToast}
              initialTab={path.endsWith("/review") ? "review" : "overview"}
            />
          )}
        </div>
      </main>
      {toast && (
        <div className="toast" role="status">
          <CheckCircle2 size={17} />
          {toast}
          <button
            onClick={() => setToast("")}
            aria-label="Dismiss notification"
          >
            <X size={14} />
          </button>
        </div>
      )}
    </div>
  );
}
