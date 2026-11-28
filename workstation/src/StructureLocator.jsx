import React, { useMemo } from "react";
import { format, issueGroup, issueType, rangeName } from "./workbench-data";

export function residueMetric(residue, layer) {
  if (!residue) return "N/A";
  if (layer === "clash")
    return Number.isFinite(residue.max_overlap_A) ? format(residue.max_overlap_A, 2) + " Å" : "Not listed";
  if (layer === "rama" || layer === "rotamer")
    return residue[layer]?.some(row => row.outlier) ? "Outlier" : "Not listed";
  return format(residue.q);
}

export function StructureLocator({data, bundle, layer, mode, focused, picked, onRegion, onResidue, onReset}) {
  const maps = useMemo(() => Object.fromEntries(["initial","final"].map(role => [
    role, new Map(bundle.review.roles[role].residues.map(r => [r.key,r]))
  ])), [bundle]);
  const isRegion = layer === "repair" || layer === "issues";
  const rows = useMemo(() => {
    if (isRegion) return [];
    const visible = mode === "compare" ? ["initial","final"] : [mode];
    const keys = new Set(visible.flatMap(role => [...maps[role].keys()]));
    return [...keys].filter(key => visible.some(role => {
      const r = maps[role].get(key);
      if (layer === "qscore") return Boolean(r);
      if (layer === "clash") return Number.isFinite(r?.max_overlap_A);
      return r?.[layer]?.some(x => x.outlier);
    })).map(key => maps[mode === "initial" ? "initial" : "final"].get(key) || maps.initial.get(key))
      .sort((a,b) => a.chain.localeCompare(b.chain) || a.seq-b.seq || (a.icode||"").localeCompare(b.icode||""));
  }, [isRegion, layer, mode, maps]);
  const regions = layer === "issues" ? bundle.catalog.issues : data.regions;
  const current = isRegion
    ? (regions.some(r => r.id === focused?.id) ? focused.id : "")
    : (rows.some(r => r.key === picked?.key) ? picked.key : "");
  function locate(value) {
    if (!value) return onReset();
    if (isRegion) return onRegion(regions.find(r => r.id === value));
    const role = mode === "initial" || (mode === "compare" && !maps.final.has(value)) ? "initial" : "final";
    onResidue(maps[role].get(value), role);
  }
  return <label className="wb-locator">{isRegion ? "Region" : "Residue"}
    <select aria-label={isRegion ? "Locate region on structure" : "Locate residue on structure"}
      value={current} onChange={e => locate(e.target.value)}>
      <option value="">Whole structure</option>
      {layer === "repair" && regions.map(r =>
        <option key={r.id} value={r.id}>{rangeName(r)} · {r.count} edited</option>)}
      {layer === "issues" && [["recommended","Recommended"],["density","Density review"],["hold","Scope holds"]].map(([id,label]) =>
        <optgroup key={id} label={label}>{regions.filter(r => issueGroup(r) === id).map(r =>
          <option key={r.id} value={r.id}>{rangeName(r)} · {issueType(r)}</option>)}</optgroup>)}
      {!isRegion && rows.map(r => <option key={r.key} value={r.key}>{r.key} {r.name} · {mode === "compare"
        ? residueMetric(maps.initial.get(r.key), layer) + " → " + residueMetric(maps.final.get(r.key), layer)
        : residueMetric(maps[mode].get(r.key), layer)}</option>)}
    </select>
  </label>;
}
