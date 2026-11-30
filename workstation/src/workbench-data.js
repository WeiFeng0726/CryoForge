export const metricInfo = {
  qscore: { name: "Q-score", digits: 3, higher: true },
  smoc: { name: "SMOC", digits: 3, higher: true },
  fsc: { name: "Local map-model FSC", digits: 3, higher: true },
  molprobity: { name: "MolProbity", digits: 3, higher: false },
  clash: { name: "Clashscore", digits: 2, higher: false },
  rama: { name: "Ramachandran outliers", digits: 2, higher: false },
  map_cc_mask: { name: "Full-map CC_mask", digits: 4, higher: true },
  half2_fixed_cc: { name: "Half-map 2 fixed-mask CC", digits: 4, higher: true },
};
export const format = (v, digits = 3) =>
  Number.isFinite(v) ? v.toFixed(digits) : "N/A";
export const countLabel = (n, singular, plural = singular + "s") =>
  `${n} ${n === 1 ? singular : plural}`;
export const rangeName = (r) =>
  `${r.chain}:${r.start}${r.start !== r.end ? "\u2013" + r.end : ""}`;
export const residueName = (r) => `${r.chain}:${r.seq}${r.icode || ""}`;
export const reasonLabel = (value) =>
  ({
    local_fullmap_density_regressed:
      "Full-map support regressed; candidate not retained",
    stage1_connectivity_or_map_gate_rejected:
      "Connectivity or density gate not passed",
    stage1_geometry_gate_rejected:
      "Geometry gate not passed; candidate not retained",
    local_halfmap_repeatability_regressed:
      "Half-map repeatability regressed; candidate not retained",
    backbone_or_geometry_regression:
      "Backbone or geometry regressed; candidate not retained",
    target_geometry_not_improved: "Target geometry did not improve",
    global_or_stage4_route_not_locally_repairable:
      "Outside the original local-repair scope",
    existing_map_halfmap_or_geometry_regression:
      "Archived density or geometry regression",
  })[value] ||
  value?.replaceAll("_", " ") ||
  "No accepted local candidate retained";
export const issueGroup = (issue) =>
  issue.recommendation === "scope_hold"
    ? "hold"
    : issue.recommendation === "density_review"
      ? "density"
      : "recommended";
export const issueType = (issue) =>
  issue.kind === "NUMBERING_GAP"
    ? "Missing coordinates"
    : issue.kind === "BAD_CN_LINK"
      ? "Backbone discontinuity"
      : "Backbone geometry outlier";
export function metricScope(metric) {
  if (metric.n)
    return `${metric.n} paired ${metric.key === "fsc" ? "local windows" : "repaired residues"}`;
  return metric.scope === "whole model" ? "Whole model" : metric.scope;
}
export function qPopulation(review, chain = "all", population = "paired") {
  const initial = review.roles.initial.residues.filter(
    (r) => chain === "all" || r.chain === chain,
  );
  const final = review.roles.final.residues.filter(
    (r) => chain === "all" || r.chain === chain,
  );
  const common = new Set(
    initial.filter((r) => Number.isFinite(r.q)).map((r) => r.key),
  );
  const paired = new Set(
    final
      .filter((r) => common.has(r.key) && Number.isFinite(r.q))
      .map((r) => r.key),
  );
  const keep = (r) =>
    Number.isFinite(r.q) && (population !== "paired" || paired.has(r.key));
  return {
    initial: initial.filter(keep),
    final: final.filter(keep),
    initialMissing: initial.filter((r) => !Number.isFinite(r.q)).length,
    finalMissing: final.filter((r) => !Number.isFinite(r.q)).length,
    initialExcluded: initial.filter(
      (r) => Number.isFinite(r.q) && !paired.has(r.key),
    ).length,
    finalExcluded: final.filter(
      (r) => Number.isFinite(r.q) && !paired.has(r.key),
    ).length,
  };
}
export function binsFor(before, after, count = 14) {
  const values = [...before, ...after].filter(Number.isFinite);
  if (!values.length) return { min: 0, max: 1, bins: [] };
  let min = Math.min(...values),
    max = Math.max(...values);
  if (max === min) {
    min -= 0.05;
    max += 0.05;
  }
  const width = (max - min) / count;
  const bins = Array.from({ length: count }, (_, i) => ({
    lo: min + i * width,
    hi: min + (i + 1) * width,
    initial: 0,
    final: 0,
  }));
  for (const [role, array] of [
    ["initial", before],
    ["final", after],
  ]) {
    for (const value of array) {
      if (!Number.isFinite(value)) continue;
      bins[Math.min(count - 1, Math.max(0, Math.floor((value - min) / width)))][
        role
      ]++;
    }
  }
  return { min, max, bins };
}
export function inBin(value, bin, isLast = false) {
  return value >= bin.lo && (isLast ? value <= bin.hi : value < bin.hi);
}
export function median(values) {
  const sorted = values
    .filter(Number.isFinite)
    .slice()
    .sort((a, b) => a - b);
  if (!sorted.length) return null;
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}
export async function fetchJSON(url, options) {
  const response = await fetch(url, options);
  const result = await response.json();
  if (!response.ok)
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : "Request failed. Check the inputs.",
    );
  return result;
}
