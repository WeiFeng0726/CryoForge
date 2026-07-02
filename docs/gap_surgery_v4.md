# Gap Surgery v4

Gap Surgery v4 replaces the previous single-action gap-stitch mindset with a
local surgery workflow:

```text
GAP_CONTEXT_AUDIT
-> GAP_CONTEXT_CLEAN
-> GAP_BOUNDARY_ANCHOR_SCAN
-> FRAGMENT_GRAPH_BUILD
-> multi-candidate generation
-> BACKBONE_ONLY_RSR / local relax
-> GAP_QC_SELECT
-> commit / rollback / Stage4
```

The main design change is that a detected gap is not automatically a missing
fragment to fill. Each gap is first classified into one of these classes:

| class | meaning | default route |
|---|---|---|
| `FALSE_LINK` | wrong peptide/fragment connectivity, often cross-fragment or cross-domain | clean/split first, then optional stitch |
| `SHORT_MISSING_GAP` | short map-supported missing backbone gap | map-first polyAla/stitch candidates |
| `UNBUILT_DENSITY` | density supports a missing local segment | map-first rebuild candidates |
| `FRAGMENTED_LOCAL_MODEL` | local wrong fragments must be removed before rebuilding | clean fragments, then anchor rebuild |
| `LOW_DENSITY_GAP` | weak map, but local reference/anchor trend is compatible | low-confidence reference-guided bridge |
| `LONG_MISSING_FRAGMENT` | longer missing fragment needing heavier candidate generation | route/preflight before coordinate repair |
| `REGISTER_AMBIGUOUS_GAP` | sequence/register/correspondence uncertain | register scan before repair |
| `NON_ACTIONABLE_GAP` | map/reference/anchors do not support automatic repair | Stage4 / expert review |

Runtime decisions do not use gold. Gold-derived metrics remain benchmark-only.

## Candidate Strategy

Map-supported short gaps use both `SHORT_GAP_POLYALA_BUILD` and
`LOCAL_BACKBONE_STITCH`, followed by `BACKBONE_ONLY_RSR` and `GAP_QC_SELECT`.

Low-density but reference-supported gaps use `REF_GUIDED_GAP_BRIDGE_LOWCONF`.
These are not high-confidence map-resolved repairs. They can be accepted only
as low-confidence/reference-guided improvements if geometry/connectivity
improves and map/neighbor quality does not worsen.

False-link or fragmented-local-model regions must run `GAP_CONTEXT_CLEAN` and
`FALSE_LINK_SPLIT_ONLY` before any stitch/rebuild attempt. This prevents the
agent from making a wrong trace more continuous.

## QC Contracts

The gap QC contract is action-family specific. It always checks:

- target-region-only or declared child-region edits;
- stable anchors;
- no new severe geometry/clash problem;
- no neighbor-region damage;
- parseable candidate coordinates.

Map-first repair additionally requires local map/path support and measures gap
closure, CA-distance break reduction, local map fit, local Q-score/FSC-Q where
available, and backbone geometry.

Reference-guided low-confidence repair requires local reference-anchor support
and map non-conflict. It does not require low-density regions to improve
Q-score/FSC-Q, because those metrics may be intrinsically weak there.

## Current Local Smoke Results

Using the latest combined patch manifest:

```text
29/29 applied cleanup patches -> SHORT_MISSING_GAP / MAP_FIRST_REPAIRABLE
```

Using the broader candidate80 Stage1 patch/action manifest:

```text
FALSE_LINK: 276
UNBUILT_DENSITY: 2
NON_ACTIONABLE_GAP: 12
```

This confirms that the next backend priority is not more direct stitch tuning.
It is clean/split-first false-link surgery plus candidate generation.

