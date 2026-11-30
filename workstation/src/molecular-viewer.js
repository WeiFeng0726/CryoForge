import { PluginContext } from "molstar/lib/mol-plugin/context";
import { DefaultPluginSpec } from "molstar/lib/mol-plugin/spec";
import { Asset } from "molstar/lib/mol-util/assets";
import { Color } from "molstar/lib/mol-util/color";
import { MolScriptBuilder as MS } from "molstar/lib/mol-script/language/builder";
import {
  StructureElement,
  StructureSelection,
  StructureProperties,
  Unit,
} from "molstar/lib/mol-model/structure";
import { Script } from "molstar/lib/mol-script/script";
import { StateTransforms } from "molstar/lib/mol-plugin-state/transforms";
import { createVolumeRepresentationParams } from "molstar/lib/mol-plugin-state/helpers/volume-representation-params";
import { Volume } from "molstar/lib/mol-model/volume";
import { setSubtreeVisibility } from "molstar/lib/mol-plugin/behavior/static/state";

const GREY = 0xb2b8c0,
  GREEN = 0x59a14f,
  ORANGE = 0xf28e2b;

function atomId(location) {
  if (!StructureElement.Location.is(location) || !Unit.isAtomic(location.unit))
    return null;
  const h = location.unit.model.atomicHierarchy;
  const residue = h.residueAtomSegments.index[location.element];
  const chain = h.chainAtomSegments.index[location.element];
  return `${h.chains.auth_asym_id.value(chain)}:${h.residues.auth_seq_id.value(residue)}${h.residues.pdbx_PDB_ins_code.value(residue) || ""}`;
}

function blend(a, b, t) {
  const channels = [16, 8, 0].map((shift) =>
    Math.round(((a >> shift) & 255) * (1 - t) + ((b >> shift) & 255) * t),
  );
  return (channels[0] << 16) + (channels[1] << 8) + channels[2];
}

function qColor(q) {
  if (!Number.isFinite(q)) return Color(0xadb5b0);
  const t = Math.max(0, Math.min(1, (q - 0.2) / 0.6));
  return Color(
    t < 0.5
      ? blend(0x3d78ac, 0xf4f5f3, t * 2)
      : blend(0xf4f5f3, 0xb8314f, (t - 0.5) * 2),
  );
}

function regionExpression(region, pad = 0) {
  return MS.struct.generator.atomGroups({
    "chain-test": MS.core.rel.eq([
      MS.struct.atomProperty.macromolecular.auth_asym_id(),
      region.chain,
    ]),
    "residue-test": MS.core.rel.inRange([
      MS.struct.atomProperty.macromolecular.auth_seq_id(),
      region.start - pad,
      region.end + pad,
    ]),
  });
}

export class MolecularViewer {
  constructor(container, onReady, onError) {
    this.container = container;
    this.onReady = onReady;
    this.onError = onError;
    this.plugin = new PluginContext(DefaultPluginSpec());
    this.parts = {};
    this.representations = [];
    this.colorMode = "repair";
    this.disposed = false;
    this.queue = Promise.resolve();
    this.providers = {};
  }
  async init() {
    const plugin = this.plugin;
    await plugin.init();
    if (this.disposed) return;
    this.canvas = document.createElement("canvas");
    this.canvas.setAttribute("aria-label", "Interactive molecular structure");
    this.container.appendChild(this.canvas);
    const success = await plugin.initViewerAsync(this.canvas, this.container);
    if (!success) throw new Error("WebGL could not be initialized.");
    plugin.canvas3d.setProps({
      camera: { mode: "orthographic" },
      renderer: {
        backgroundColor: Color(0xf8f9fb),
        ambientIntensity: 0.65,
        selectColor: Color(0xd5a32a),
      },
      cameraFog: { name: "off", params: {} },
      marking: { enabled: true },
    });
    this.resize = new ResizeObserver(() => plugin.canvas3d?.requestResize());
    this.resize.observe(this.container);
    this.clickSubscription = plugin.behaviors.interaction.click.subscribe(
      ({ current }) => {
        if (!StructureElement.Loci.is(current.loci) || !this.onPick) return;
        const loc = StructureElement.Loci.getFirstLocation(current.loci);
        if (!loc || !Unit.isAtomic(loc.unit)) return;
        const p = StructureProperties;
        const role = Object.keys(this.parts).find((role) =>
          this.parts[role].structure.data.models.some(
            (m) => m.id === loc.unit.model.id,
          ),
        );
        if (!role) return;
        this.onPick({
          key: atomId(loc),
          chain: p.chain.auth_asym_id(loc),
          seq: p.residue.auth_seq_id(loc),
          icode: p.residue.pdbx_PDB_ins_code(loc) || "",
          name: p.residue.auth_comp_id(loc),
          atom: p.atom.auth_atom_id(loc),
          altloc: p.atom.label_alt_id(loc),
          role,
          xyz: [p.atom.x(loc), p.atom.y(loc), p.atom.z(loc)],
        });
      },
    );
    const factory = (ctx, props) => ({
      factory,
      granularity: "group",
      props,
      description: "CryoForge source residue scores",
      color: (location) => {
        const key = atomId(location);
        const role = props.role || "final";
        if (this.colorMode === "qscore")
          return qColor(this.data?.qscores?.[role]?.[key]);
        return Color(
          this.edited?.has(key) ? (role === "initial" ? ORANGE : GREEN) : GREY,
        );
      },
    });
    plugin.representation.structure.themes.colorThemeRegistry.add({
      name: "cryoforge-residue",
      label: "CryoForge",
      category: "Custom",
      factory,
      getParams: () => ({}),
      defaultValues: {},
      isApplicable: () => true,
    });
    this.ready = true;
  }
  async load(data, mode = "final", style = "cartoon", colorMode = "repair") {
    this.data = data;
    this.residueEvidence = Object.fromEntries(
      ["initial", "final"].map((role) => [
        role,
        new Map(
          (data.review?.roles[role]?.residues || []).map((r) => [r.key, r]),
        ),
      ]),
    );
    this.edited = new Set(
      data.regions.flatMap((r) => r.edited.map((n) => `${r.chain}:${n}`)),
    );
    this.issueColors = new Map();
    for (const issue of data.review?.unresolved?.issues || []) {
      for (const key of issue.present_keys) {
        const previous = this.issueColors.get(key);
        if (issue.recommendation === "scope_hold") {
          if (previous == null) this.issueColors.set(key, 0x8063a1);
        } else if (issue.kind !== "NUMBERING_GAP") {
          this.issueColors.set(key, 0xd9534f);
        } else if (previous !== 0xd9534f) {
          this.issueColors.set(key, 0xd5a32a);
        }
      }
    }
    this.colorMode = colorMode;
    await this.init();
    if (this.disposed) return;
    const plugin = this.plugin;
    for (const role of ["initial", "final"]) {
      const asset = await this.loadAsset(data.models[role], false);
      if (this.disposed) return;
      const trajectory = await plugin.builders.structure.parseTrajectory(
        asset,
        data.models[role].endsWith(".pdb") ? "pdb" : "mmcif",
      );
      if (this.disposed) return;
      const model = await plugin.builders.structure.createModel(trajectory);
      if (this.disposed) return;
      const structure = await plugin.builders.structure.createStructure(model);
      const component =
        await plugin.builders.structure.tryCreateComponentStatic(
          structure,
          "polymer",
        );
      this.parts[role] = { structure, component, asset };
    }
    await this.setRepresentation(style, colorMode);
    this.setMode(mode);
    plugin.managers.camera.reset(undefined, 0);
    await new Promise((resolve) => setTimeout(resolve, 150));
    const snapshot = plugin.canvas3d.camera.getSnapshot();
    const target = snapshot.target;
    plugin.managers.camera.setSnapshot(
      {
        ...snapshot,
        position: snapshot.position.map(
          (v, i) => target[i] + (v - target[i]) * 0.84,
        ),
      },
      0,
    );
    this.home = plugin.canvas3d.camera.getSnapshot();
    this.onReady?.();
  }
  async loadAsset(url, isBinary) {
    const options = { state: { isGhost: true } };
    if (!window.cryoViewerModule)
      return this.plugin.builders.data.download({ url: Asset.Url(url), isBinary }, options);
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Embedded resource unavailable: ${url}`);
    const data = isBinary ? new Uint8Array(await response.arrayBuffer()) : await response.text();
    return this.plugin.builders.data.rawData({ data, label: url.split("/").pop() }, options);
  }
  setMode(mode) {
    this.mode = mode;
    for (const role of ["initial", "final"]) {
      if (!this.parts[role]) continue;
      const visible = mode === "overlay" || mode === role;
      setSubtreeVisibility(
        this.plugin.state.data,
        this.parts[role].structure.ref,
        !visible,
      );
    }
    this.plugin.canvas3d?.requestDraw();
  }
  async setRepresentation(style = "cartoon", colorMode = "repair") {
    if (this.disposed) return;
    this.colorMode = colorMode;
    this.style = style;
    if (this.representations.length) {
      const update = this.plugin.build();
      for (const rep of this.representations) update.delete(rep.ref);
      await update.commit();
      this.representations = [];
    }
    for (const role of ["initial", "final"]) {
      const { component } = this.parts[role];
      // Each model gets its own provider so scores never leak across the pair.
      const key = "cryoforge-" + role;
      const factory = (ctx, props) => ({
        factory,
        granularity: "group",
        props,
        color: (loc) => {
          const id = atomId(loc);
          const residue = this.residueEvidence[role].get(id);
          if (colorMode === "qscore")
            return qColor(this.data.qscores[role]?.[id]);
          if (colorMode === "issues")
            return Color(this.issueColors.get(id) ?? 0xaab7bc);
          if (colorMode === "rama" || colorMode === "rotamer")
            return Color(residue?.[colorMode]?.some(row => row.outlier) ? 0xd9534f : 0xaab7bc);
          if (colorMode === "clash") {
            const v = residue?.max_overlap_A;
            return Color(
              v == null
                ? 0xaab7bc
                : blend(
                    0xf4d19c,
                    0xac243e,
                    Math.min(1, Math.max(0, (v - 0.4) / 0.8)),
                  ),
            );
          }
          return Color(
            this.edited.has(id) ? (role === "initial" ? ORANGE : GREEN) : GREY,
          );
        },
      });
      if (this.providers[role])
        this.plugin.representation.structure.themes.colorThemeRegistry.remove(
          this.providers[role],
        );
      this.providers[role] = {
        name: key,
        label: key,
        category: "Custom",
        factory,
        getParams: () => ({}),
        defaultValues: {},
        isApplicable: () => true,
      };
      this.plugin.representation.structure.themes.colorThemeRegistry.add(
        this.providers[role],
      );
      const type =
        style === "atoms"
          ? "ball-and-stick"
          : style === "backbone"
            ? "backbone"
            : "cartoon";
      const rep =
        await this.plugin.builders.structure.representation.addRepresentation(
          component,
          {
            type,
            color: key,
            typeParams: {
              alpha: 1,
              quality: "medium",
              sizeFactor:
                style === "atoms" ? 0.2 : style === "backbone" ? 0.25 : 0.33,
              tubularHelices: false,
              aspectRatio: 5,
              ignoreHydrogens: true,
            },
          },
        );
      this.representations.push(rep);
    }
    this.setMode(this.mode || "final");
    this.selectResidues(this.selection || []);
  }
  async setDensity(visible, alpha = 0.3, contour) {
    if (!this.ready || this.disposed || !this.data.density) return;
    if (visible && !this.volumeRep) {
      const plugin = this.plugin;
      const data = await this.loadAsset(this.data.density.url, true);
      const parsed = await plugin.dataFormats.get("ccp4").parse(plugin, data);
      this.volume = parsed.volume;
      this.volumeRep = await plugin
        .build()
        .to(parsed.volume)
        .apply(
          StateTransforms.Representation.VolumeRepresentation3D,
          createVolumeRepresentationParams(plugin, parsed.volume.data, {
            type: "isosurface",
            typeParams: {
              isoValue: Volume.IsoValue.absolute(
                contour ?? this.data.density.isovalue,
              ),
              alpha,
              tryUseGpu: false,
            },
            color: "uniform",
            colorParams: { value: Color(0xd9dde3) },
          }),
        )
        .commit();
    }
    if (this.volumeRep) {
      this.plugin.state.data.updateCellState(this.volumeRep.ref, {
        isHidden: !visible,
      });
      this.volumeRep.obj?.data.repr.setState({ pickable: false });
      if (visible) {
        await this.plugin
          .build()
          .to(this.volumeRep)
          .update((old) => {
            old.type.params.alpha = alpha;
            old.type.params.isoValue = Volume.IsoValue.absolute(
              contour ?? this.data.density.isovalue,
            );
          })
          .commit();
      }
    }
  }
  selectResidues(residues) {
    this.selection = residues;
    if (!this.ready || this.disposed) return;
    this.plugin.managers.interactivity.lociSelects.deselectAll();
    if (!residues.length) return;
    const tests = residues.map((r) =>
      MS.core.logic.and([
        MS.core.rel.eq([
          MS.struct.atomProperty.macromolecular.auth_asym_id(),
          r.chain,
        ]),
        MS.core.rel.eq([
          MS.struct.atomProperty.macromolecular.auth_seq_id(),
          r.seq,
        ]),
        MS.core.rel.eq([
          MS.struct.atomProperty.macromolecular.pdbx_PDB_ins_code(),
          r.icode || "",
        ]),
      ]),
    );
    const expr = MS.struct.generator.atomGroups({
      "residue-test": MS.core.logic.or(tests),
    });
    for (const part of Object.values(this.parts)) {
      const selection = Script.getStructureSelection(expr, part.structure.data);
      this.plugin.managers.interactivity.lociSelects.select(
        { loci: StructureSelection.toLociWithSourceUnits(selection) },
        false,
      );
    }
  }
  async measureAtoms(atoms) {
    if (this.disposed || !this.ready) return;
    if (this.distanceSelection) {
      await this.plugin.build().delete(this.distanceSelection.ref).commit();
      this.distanceSelection = null;
    }
    if (atoms.length !== 2) return;
    const loci = atoms.map((atom) => {
      const expr = MS.struct.generator.atomGroups({
        "chain-test": MS.core.rel.eq([
          MS.struct.atomProperty.macromolecular.auth_asym_id(),
          atom.chain,
        ]),
        "residue-test": MS.core.logic.and([
          MS.core.rel.eq([
            MS.struct.atomProperty.macromolecular.auth_seq_id(),
            atom.seq,
          ]),
          MS.core.rel.eq([
            MS.struct.atomProperty.macromolecular.pdbx_PDB_ins_code(),
            atom.icode || "",
          ]),
        ]),
        "atom-test": MS.core.logic.and([
          MS.core.rel.eq([
            MS.struct.atomProperty.macromolecular.auth_atom_id(),
            atom.atom,
          ]),
          MS.core.rel.eq([
            MS.struct.atomProperty.macromolecular.label_alt_id(),
            atom.altloc || "",
          ]),
        ]),
      });
      return StructureSelection.toLociWithSourceUnits(
        Script.getStructureSelection(
          expr,
          this.parts[atom.role].structure.data,
        ),
      );
    });
    const distance =
      await this.plugin.managers.structure.measurement.addDistance(
        loci[0],
        loci[1],
      );
    this.distanceSelection = distance?.selection;
  }
  focus(region) {
    if (!this.ready || this.disposed) return;
    if (!region) {
      this.reset();
      return;
    }
    const role = this.mode === "initial" ? "initial" : "final";
    const structure = this.parts[role].structure.data;
    const selection = Script.getStructureSelection(
      regionExpression(region, 10),
      structure,
    );
    const loci = StructureSelection.toLociWithSourceUnits(selection);
    this.plugin.managers.camera.focusLoci(loci, {
      durationMs: 350,
      minRadius: 8,
      extraRadius: 4,
    });
  }
  reset() {
    if (this.home) {
      const camera = this.plugin.canvas3d.camera;
      const fitted = camera.getFocus(
        this.home.target,
        this.home.radius,
        this.home.up,
        undefined,
        this.home,
      );
      camera.setState(fitted, 0);
      this.plugin.canvas3d.requestDraw();
    } else this.plugin.managers.camera.reset(undefined, 350);
  }
  rotate() {
    if (!this.ready) return;
    const camera = this.plugin.canvas3d.camera;
    const s = camera.getSnapshot();
    const [x, y, z] = s.position;
    const t = s.target;
    const dx = x - t[0],
      dz = z - t[2];
    this.plugin.managers.camera.setSnapshot(
      { ...s, position: [t[0] + dz, y, t[2] - dx] },
      450,
    );
  }
  snapshot() {
    return this.plugin.canvas3d?.camera.getSnapshot();
  }
  sync(snapshot) {
    if (snapshot && this.plugin.canvas3d) {
      this.plugin.canvas3d.camera.setState(snapshot, 0);
      this.plugin.canvas3d.requestDraw();
    }
  }
  screenshot() {
    this.plugin.helpers.viewportScreenshot?.download(
      `CryoForge_${this.data.id}_${this.mode}`,
    );
  }
  dispose() {
    this.disposed = true;
    this.resize?.disconnect();
    this.clickSubscription?.unsubscribe();
    this.plugin.dispose();
    this.canvas?.remove();
  }
}
