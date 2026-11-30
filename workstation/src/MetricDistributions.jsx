import React, { useContext, useEffect, useMemo, useState } from "react";
import { ArrowRight, Focus, Info } from "lucide-react";
import {
  binsFor,
  format,
  inBin,
  median,
  metricInfo,
  metricScope,
  qPopulation,
} from "./workbench-data";

const MetricRoles = React.createContext({ initial: "Initial", final: "Post-QC" });
const color = { initial: "#F28E2B", final: "#59A14F" };
function Legend() {
  const roleText = useContext(MetricRoles);
  return (
    <div className="wb-plot-legend">
      {Object.keys(color).map((role) => (
        <span key={role}>
          <i style={{ background: color[role] }} />
          {roleText[role]}
        </span>
      ))}
    </div>
  );
}
function Histogram({ before, after, name, onSelect, selected }) {
  const roleText = useContext(MetricRoles);
  const values = useMemo(
    () =>
      binsFor(
        before.map((r) => r.value),
        after.map((r) => r.value),
      ),
    [before, after],
  );
  const peak = Math.max(1, ...values.bins.flatMap((b) => [b.initial, b.final]));
  const x = (i) => 58 + (i / Math.max(1, values.bins.length)) * 710;
  const bar = 710 / Math.max(1, values.bins.length);
  return (
    <svg
      className="wb-histogram"
      viewBox="0 0 800 280"
      role="img"
      aria-label={`${name} histogram`}
    >
      {[0, 0.5, 1].map((t) => (
        <g key={t}>
          <line
            x1="58"
            x2="768"
            y1={218 - t * 184}
            y2={218 - t * 184}
            stroke="#e5eaed"
          />
          <text
            x="45"
            y={222 - t * 184}
            textAnchor="end"
            fontSize="11"
            fill="#6e7b85"
          >
            {Math.round(t * peak)}
          </text>
        </g>
      ))}
      <text x="16" y="24" fontSize="11" fill="#6e7b85">
        Count
      </text>
      {values.bins.map((bin, i) => (
        <g key={i}>
          {["initial", "final"].map((role, j) => (
            <rect
              key={role}
              data-testid={`hist-${role}-${i}`}
              x={x(i) + 3 + (j * (bar - 6)) / 2}
              y={218 - (bin[role] / peak) * 184}
              width={(bar - 6) / 2}
              height={(bin[role] / peak) * 184}
              fill={color[role]}
              opacity={
                selected?.index === i && selected.role === role ? 1 : 0.78
              }
              role="button"
              tabIndex="0"
              aria-label={`${roleText[role]} ${format(bin.lo, 2)} to ${format(bin.hi, 2)}; ${bin[role]} records`}
              onClick={() =>
                onSelect({
                  index: i,
                  role,
                  bin,
                  rows: (role === "initial" ? before : after).filter((r) =>
                    inBin(r.value, bin, i === values.bins.length - 1),
                  ),
                })
              }
              onKeyDown={(e) => {
                if (e.key === "Enter")
                  onSelect({
                    index: i,
                    role,
                    bin,
                    rows: (role === "initial" ? before : after).filter((r) =>
                      inBin(r.value, bin, i === values.bins.length - 1),
                    ),
                  });
              }}
            >
              <title>
                {roleText[role]} / {format(bin.lo, 3)}–{format(bin.hi, 3)} / n ={" "}
                {bin[role]}
              </title>
            </rect>
          ))}
        </g>
      ))}
      {[0, 0.25, 0.5, 0.75, 1].map((t) => (
        <text
          key={t}
          x={58 + t * 710}
          y="241"
          textAnchor="middle"
          fontSize="11"
          fill="#6e7b85"
        >
          {format(values.min + t * (values.max - values.min), 2)}
        </text>
      ))}
      <text x="413" y="271" textAnchor="middle" fontSize="12" fill="#42535e">
        {name}
      </text>
    </svg>
  );
}
function SequencePlot({ before, after, kind, onSelect }) {
  const roleText = useContext(MetricRoles);
  const all = [...before, ...after];
  const lo = Math.min(...all.map((r) => r.seq)),
    hi = Math.max(...all.map((r) => r.seq));
  if (!all.length)
    return <div className="wb-no-data">No source records in this range</div>;
  const x = (seq) => 58 + ((seq - lo) / Math.max(1, hi - lo)) * 710;
  return (
    <svg
      className="wb-sequence-plot"
      viewBox="0 0 800 190"
      role="img"
      aria-label={
        kind === "qscore"
          ? "Q-score sequence profile"
          : "Outlier sequence positions"
      }
    >
      {[0, 0.5, 1].map((q) => (
        <g key={q}>
          <line
            x1="58"
            x2="768"
            y1={144 - q * 115}
            y2={144 - q * 115}
            stroke="#e8edef"
          />
          {kind === "qscore" && (
            <text
              x="44"
              y={148 - q * 115}
              fontSize="10"
              fill="#7b8791"
              textAnchor="end"
            >
              {q}
            </text>
          )}
        </g>
      ))}
      {[
        ["initial", before],
        ["final", after],
      ].map(([role, rows]) => {
        let path = "";
        rows.forEach((r, i) => {
          path += `${i && r.seq <= rows[i - 1].seq + 1 ? "L" : "M"}${x(r.seq)} ${144 - r.value * 115} `;
        });
        return (
          <g key={role}>
            {kind === "qscore" && (
              <path
                d={path}
                fill="none"
                stroke={color[role]}
                strokeWidth="1.5"
                opacity=".8"
              />
            )}
            {rows.map((r, i) => (
              <circle
                key={r.key + i}
                cx={x(r.seq)}
                cy={
                  kind === "qscore"
                    ? 144 - r.value * 115
                    : role === "initial"
                      ? 65
                      : 112
                }
                r={kind === "qscore" ? 2 : 4}
                fill={color[role]}
                role="button"
                tabIndex={i % 25 === 0 ? 0 : -1}
                aria-label={`Locate ${roleText[role]} ${r.key}`}
                onClick={() => onSelect({ role, rows: [r] })}
                onKeyDown={(e) => {
                  if (e.key === "Enter") onSelect({ role, rows: [r] });
                }}
              >
                <title>
                  {r.key}:{" "}
                  {kind === "qscore" ? format(r.value) : "Outlier record"}
                </title>
              </circle>
            ))}
          </g>
        );
      })}
      {[0, 0.25, 0.5, 0.75, 1].map((t) => (
        <text
          key={t}
          x={58 + t * 710}
          y="176"
          textAnchor="middle"
          fontSize="10"
          fill="#7b8791"
        >
          {Math.round(lo + t * (hi - lo))}
        </text>
      ))}
    </svg>
  );
}
function RamaScatter({ before, after, onSelect }) {
  return (
    <svg
      className="wb-rama-scatter"
      viewBox="0 0 500 350"
      role="img"
      aria-label="Archived Ramachandran outlier plot"
    >
      {[-180, -90, 0, 90, 180].map((v) => (
        <g key={v}>
          <line
            x1={70 + ((v + 180) / 360) * 340}
            x2={70 + ((v + 180) / 360) * 340}
            y1="18"
            y2="290"
            stroke="#e5eaed"
          />
          <line
            x1="70"
            x2="410"
            y1={290 - ((v + 180) / 360) * 272}
            y2={290 - ((v + 180) / 360) * 272}
            stroke="#e5eaed"
          />
          <text
            x={70 + ((v + 180) / 360) * 340}
            y="310"
            textAnchor="middle"
            fontSize="11"
            fill="#6e7b85"
          >
            {v}
          </text>
          <text
            x="57"
            y={294 - ((v + 180) / 360) * 272}
            textAnchor="end"
            fontSize="11"
            fill="#6e7b85"
          >
            {v}
          </text>
        </g>
      ))}
      {[
        ["initial", before],
        ["final", after],
      ].map(([role, rows]) =>
        rows.map((r, i) => (
          <circle
            key={role + i}
            cx={70 + ((r.phi + 180) / 360) * 340}
            cy={290 - ((r.psi + 180) / 360) * 272}
            r={role === "initial" ? 5 : 3.5}
            fill={role === "initial" ? "white" : color[role]}
            stroke={color[role]}
            strokeWidth="1.5"
            role="button"
            tabIndex="0"
            aria-label={`Select outlier ${role} ${r.key}`}
            onClick={() => onSelect({ role, rows: [r] })}
            onKeyDown={(e) => {
              if (e.key === "Enter") onSelect({ role, rows: [r] });
            }}
          >
            <title>
              {r.key} / phi {format(r.phi, 1)} / psi {format(r.psi, 1)}
            </title>
          </circle>
        )),
      )}
      <text x="240" y="343" textAnchor="middle" fontSize="12">
        φ (°)
      </text>
      <text x="22" y="163" fontSize="12" transform="rotate(-90 22 163)">
        ψ (°)
      </text>
    </svg>
  );
}
function Aggregate({ metric }) {
  const roleText = useContext(MetricRoles);
  if (!metric)
    return (
      <div className="wb-no-data">Metric not archived for this result</div>
    );
  if (!Number.isFinite(metric.initial) || !Number.isFinite(metric.final))
    return (
      <div className="wb-no-data">
        Paired scores unavailable. No change plot shown.
      </div>
    );
  const max = Math.max(metric.initial, metric.final, 0.01) * 1.25;
  const y = (value) => 210 - (value / max) * 150;
  return (
    <>
      <div className="wb-aggregate-scope">
        {metricScope(metric)} · Source score
      </div>
      <svg
        className="wb-aggregate"
        viewBox="0 0 600 260"
        role="img"
        aria-label={`${metricInfo[metric.key].name} before / after scores`}
      >
        {[0, 0.5, 1].map((t) => (
          <g key={t}>
            <line
              x1="100"
              x2="525"
              y1={210 - t * 150}
              y2={210 - t * 150}
              stroke="#e5eaed"
            />
            <text
              x="85"
              y={214 - t * 150}
              textAnchor="end"
              fontSize="11"
              fill="#6e7b85"
            >
              {format(t * max, 2)}
            </text>
          </g>
        ))}
        <path
          d={`M205 ${y(metric.initial)} L435 ${y(metric.final)}`}
          stroke="#a4afb7"
          strokeWidth="2"
          fill="none"
        />
        {[
          ["initial", metric.initial, 205],
          ["final", metric.final, 435],
        ].map(([role, value, x]) => (
          <g key={role}>
            <circle cx={x} cy={y(value)} r="6" fill={color[role]} />
            <text
              x={x}
              y={y(value) - 16}
              textAnchor="middle"
              fontSize="17"
              fill="#222222"
              fontWeight="700"
            >
              {format(value, metricInfo[metric.key].digits)}
              {metric.unit === "%" ? "%" : ""}
            </text>
            <text
              x={x}
              y="244"
              textAnchor="middle"
              fontSize="12"
              fill="#54626d"
            >
              {roleText[role]}
            </text>
          </g>
        ))}
      </svg>
      <div className="wb-data-note">
        <Info size={14} />
        {metric.summary_method || "Summary scores only; no archived local distribution."}
      </div>
      {metric.components && (
        <table className="wb-component-scores" aria-label="MolProbity component scores">
          <thead><tr><th>Component</th><th>{roleText.initial}</th><th>{roleText.final}</th></tr></thead>
          <tbody>{metric.components.map((component) => (
            <tr key={component.key}>
              <th>{component.label} {component.higher_better ? "↑" : "↓"}</th>
              {["initial","final"].map((role)=>(
                <td key={role}>
                  {format(component[role],2)}{component.unit}
                  {component.populations && <small>{component.populations[role].numerator}/{component.populations[role].denominator} residues</small>}
                </td>
              ))}
            </tr>
          ))}</tbody>
        </table>
      )}
    </>
  );
}

export function MetricDistributions(props) {
  const comparison = props.data.comparison;
  return comparison ? (
    <MetricRoles.Provider value={{ initial: comparison.baseline_label, final: comparison.candidate_label }}>
      <MetricDistributionsBody {...props} />
    </MetricRoles.Provider>
  ) : <MetricDistributionsBody {...props} />;
}

function MetricDistributionsBody({
  data,
  review,
  metric,
  onMetric,
  onLocate,
}) {
  const roleText = useContext(MetricRoles);
  const [chain, setChain] = useState("all"),
    [population, setPopulation] = useState("paired"),
    [selection, setSelection] = useState(null);
  useEffect(() => setSelection(null), [metric]);
  const chains = [...new Set(review.roles.final.residues.map((r) => r.chain))];
  const q = useMemo(
    () => qPopulation(review, chain, population),
    [review, chain, population],
  );
  const isAggregate = ["molprobity", "clash", "smoc", "fsc", "map_cc_mask", "half2_fixed_cc"].includes(metric);
  const selectedMetric = data.metrics.find((m) => m.key === metric);
  const raw = (role, type) =>
    review.roles[role].validation[type].records.filter(
      (r) =>
        chain === "all" ||
        r.key.startsWith(chain + ":") ||
        r.target?.startsWith(chain + ":"),
    );
  const asQ = (role) => q[role].map((r) => ({ ...r, value: r.q }));
  const asClash = (role) =>
    raw(role, "clashscore").map((r) => ({ ...r, value: r.overlap_A }));
  const asOutlier = (role, type) =>
    raw(role, type).map((r) => ({
      ...r,
      seq: review.roles[role].residues.find((x) => x.key === r.key)?.seq ?? 0,
      value: 1,
    }));
  const before =
    metric === "qscore"
      ? asQ("initial")
      : metric === "probe"
        ? asClash("initial")
        : metric === "rama"
          ? asOutlier("initial", "ramalyze")
          : metric === "rotamer"
            ? asOutlier("initial", "rotalyze")
            : [];
  const after =
    metric === "qscore"
      ? asQ("final")
      : metric === "probe"
        ? asClash("final")
        : metric === "rama"
          ? asOutlier("final", "ramalyze")
          : metric === "rotamer"
            ? asOutlier("final", "rotalyze")
            : [];
  const title =
    metric === "probe"
      ? "Probe overlap（Å）"
      : metric === "rotamer"
        ? "Rotamer outlier positions"
        : metric === "rama"
          ? "Ramachandran outliers"
          : metricInfo[metric]?.name;
  const changeMetric = (value) => {
    onMetric(value);
    setSelection(null);
  };
  const selectedKeys = selection
    ? [
        ...new Set(
          selection.rows.flatMap((r) =>
            r.target ? [r.key, r.target] : [r.key],
          ),
        ),
      ]
    : [];
  return (
    <section className="wb-distributions">
      <div className="wb-distribution-controls">
        <label>
          Metric
          <select
            aria-label="Distribution metric"
            value={metric}
            onChange={(e) => changeMetric(e.target.value)}
          >
            <option value="qscore">Q-score</option>
            <option value="rama">Ramachandran outliers</option>
            <option value="rotamer">Rotamer outliers</option>
            <option value="probe">Probe overlap</option>
            <option value="molprobity">MolProbity · Summary score</option>
            <option value="clash">Clashscore · Summary score</option>
            <option value="smoc">SMOC · Summary score</option>
            <option value="fsc">Local map-model FSC · Summary score</option>
            {data.metrics.filter((m) => ["map_cc_mask", "half2_fixed_cc"].includes(m.key)).map((m) => (
              <option key={m.key} value={m.key}>{metricInfo[m.key].name} · Summary score</option>
            ))}
          </select>
        </label>
        <label>
          Chain
          <select
            aria-label="Chain filter"
            value={isAggregate ? "all" : chain}
            disabled={isAggregate}
            onChange={(e) => {
              setChain(e.target.value);
              setSelection(null);
            }}
          >
            <option value="all">All chains</option>
            {chains.map((c) => (
              <option key={c} value={c}>
                Chain {c}
              </option>
            ))}
          </select>
        </label>
        {metric === "qscore" && (
          <label>
            Population
            <select
              aria-label="Q-score population"
              value={population}
              onChange={(e) => {
                setPopulation(e.target.value);
                setSelection(null);
              }}
            >
              <option value="paired">Shared residues · paired</option>
              <option value="all">All modeled residues</option>
            </select>
          </label>
        )}
      </div>
      <div className="wb-distribution-title">
        <div>
          <h2>
            {title}
            {isAggregate && (
              <span className="wb-metric-direction">
                {metricInfo[metric]?.higher
                  ? "↑ Higher is better"
                  : "↓ Lower is better"}
              </span>
            )}
          </h2>
          <p>
            {metric === "qscore"
              ? data.comparison ? "Paired residue-level Q-score" : "Archived residue-level Q-score"
              : metric === "probe"
                ? "Original clash contact records; residue endpoints are not double-counted"
                : metric === "rama" || metric === "rotamer"
                  ? "Outliers only, not the full conformation distribution"
                  : "Original whole-model or paired-region summaries, not residue-level scores"}
          </p>
        </div>
        <Legend />
      </div>
      {!isAggregate && (
        <div className="wb-distribution-stats">
          <span>
            {roleText.initial} <strong>{before.length}</strong>{" "}
            {metric === "qscore" ? "residues" : "records"}
          </span>
          <ArrowRight size={14} />
          <span>
            {roleText.final} <strong>{after.length}</strong>{" "}
            {metric === "qscore" ? "residues" : "records"}
          </span>
          {["qscore", "probe"].includes(metric) && (
            <span className="wb-stat-median">
              Median <b>{format(median(before.map((r) => r.value)))}</b> →{" "}
              <b>{format(median(after.map((r) => r.value)))}</b>
            </span>
          )}
        </div>
      )}
      <div className="wb-chart-body">
        {isAggregate ? (
          <Aggregate metric={selectedMetric} />
        ) : metric === "qscore" || metric === "probe" ? (
          <Histogram
            before={before}
            after={after}
            name={title}
            onSelect={setSelection}
            selected={selection}
          />
        ) : metric === "rama" ? (
          <RamaScatter before={before} after={after} onSelect={setSelection} />
        ) : chains.length === 1 || chain !== "all" ? (
          <SequencePlot
            before={before}
            after={after}
            kind="rotamer"
            onSelect={setSelection}
          />
        ) : (
          <div className="wb-no-data">
            All-chain outlier records are listed below
          </div>
        )}
      </div>
      {metric === "qscore" && (
        <>
          <div className="wb-data-note">
            {population === "paired"
              ? `Outside paired set: ${roleText.initial} ${q.initialExcluded}; ${roleText.final} ${q.finalExcluded}.`
              : "Populations may differ across models."}
            Missing Q-score: {q.initialMissing} / {q.finalMissing} (not
            zero-filled).
          </div>
          {chains.length === 1 || chain !== "all" ? (
            <div className="wb-profile-section">
              <h3>Sequence profile</h3>
              <SequencePlot
                before={before}
                after={after}
                kind="qscore"
                onSelect={setSelection}
              />
            </div>
          ) : null}
        </>
      )}
      {!isAggregate && (
        <div className="wb-chart-selection">
          <div>
            <strong>
              {selection
                ? `${roleText[selection.role]} · Selected ${selection.rows.length} records`
                : "No chart records selected"}
            </strong>
            <span>
              {selection?.bin
                ? `${format(selection.bin.lo)}–${format(selection.bin.hi)}`
                : selectedKeys.slice(0, 8).join(", ")}
            </span>
          </div>
          <button
            className="button secondary"
            disabled={!selectedKeys.length}
            onClick={() => onLocate(selectedKeys, selection.role)}
          >
            <Focus size={15} />
            Locate in structure
          </button>
        </div>
      )}
      {["rama", "rotamer", "probe"].includes(metric) && (
        <div className="wb-source-records">
          <h3>Source records</h3>
          <div className="wb-record-table">
            <table>
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Residue</th>
                  <th>
                    {metric === "probe"
                      ? "Clashing atom pair"
                      : metric === "rama"
                        ? "φ / ψ（°）"
                        : "Classification"}
                  </th>
                  <th>{metric === "probe" ? "Overlap (Å)" : "Source score"}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {[
                  ["initial", before],
                  ["final", after],
                ].flatMap(([role, rows]) =>
                  rows.map((r, i) => (
                    <tr key={role + i}>
                      <td>{roleText[role]}</td>
                      <td>{r.key}</td>
                      <td>
                        {metric === "probe"
                          ? `${r.atom} / ${r.target} ${r.target_atom}`
                          : metric === "rama"
                            ? `${format(r.phi, 1)} / ${format(r.psi, 1)}`
                            : r.classification}
                      </td>
                      <td>
                        {format(metric === "probe" ? r.overlap_A : r.score)}
                      </td>
                      <td>
                        <button
                          className="wb-inline-command"
                          onClick={() =>
                            onLocate(
                              r.target ? [r.key, r.target] : [r.key],
                              role,
                            )
                          }
                        >
                          <Focus size={13} />
                          Locate
                        </button>
                      </td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
