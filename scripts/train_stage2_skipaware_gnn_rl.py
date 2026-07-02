from __future__ import annotations

import argparse
import csv
import json
import random
import time
from collections import Counter
from pathlib import Path
from typing import Dict, List, Sequence

import torch
import torch.nn.functional as F
from torch import nn
from torch.utils.data import DataLoader, Dataset


def read_tsv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_ready(payload), indent=2, ensure_ascii=False), encoding="utf-8")


def json_ready(value: object) -> object:
    if isinstance(value, Counter):
        return dict(value)
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    return value


def safe_float(value: object, default: float = 0.0) -> float:
    text = str(value or "").strip()
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        return default


def safe_bool(value: object) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y"}


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)


def build_vocab(values: Sequence[str], extra: Sequence[str] = ()) -> Dict[str, int]:
    ordered: List[str] = []
    for value in list(extra) + sorted(set(v for v in values if v)):
        if value and value not in ordered:
            ordered.append(value)
    if "<unk>" not in ordered:
        ordered.insert(0, "<unk>")
    return {value: index for index, value in enumerate(ordered)}


def label_id(value: str, vocab: Dict[str, int]) -> int:
    return vocab.get(value, vocab.get("<unk>", 0))


def split_rows(rows: Sequence[Dict[str, str]], split: str) -> List[Dict[str, str]]:
    selected = [row for row in rows if row.get("split") == split]
    if selected or split != "train":
        return selected
    return list(rows)


def is_stable_accept(row: Dict[str, str]) -> bool:
    return row.get("qc_gate_actionability_class") in {
        "stable_acceptable",
        "touched_stable_acceptable",
        "no_op_but_acceptable",
    }


class Stage2GraphDataset(Dataset):
    def __init__(self, rows: Sequence[Dict[str, str]], vocab: Dict[str, Dict[str, int]], kind: str) -> None:
        self.rows = list(rows)
        self.vocab = vocab
        self.kind = kind
        self._cache: Dict[str, Dict[str, torch.Tensor]] = {}

    def __len__(self) -> int:
        return len(self.rows)

    def _load_graph(self, graph_path: str) -> Dict[str, torch.Tensor]:
        graph = self._cache.get(graph_path)
        if graph is None:
            graph = torch.load(graph_path, map_location="cpu")
            self._cache[graph_path] = graph
        return graph

    def __getitem__(self, index: int) -> Dict[str, object]:
        row = self.rows[index]
        graph = self._load_graph(row["graph_path"])
        item: Dict[str, object] = {
            "x": graph["x"],
            "edge_index": graph["edge_index"],
            "edge_attr": graph["edge_attr"],
            "graph_attr": graph["graph_attr"],
            "sample_id": row.get("sample_id", ""),
            "region_id": row.get("region_id", ""),
        }
        if self.kind == "region":
            item.update(
                {
                    "subtype": label_id(row.get("level2_error_subtype", ""), self.vocab["subtype"]),
                    "need": label_id(row.get("qc_gate_repairability_status", ""), self.vocab["need"]),
                    "acceptance": label_id(row.get("qc_gate_actionability_class", ""), self.vocab["acceptance"]),
                    "needs_action": 1.0 if row.get("qc_gate_repairability_status") == "required_cleanup" else 0.0,
                    "stable_accept": 1.0 if is_stable_accept(row) else 0.0,
                    "has_positive": 1.0 if safe_bool(row.get("has_positive_action")) else 0.0,
                    "severity": safe_float(row.get("region_severity_score")),
                }
            )
        else:
            item.update(
                {
                    "action": label_id(row.get("action_name", ""), self.vocab["action"]),
                    "legal": 1.0 if safe_bool(row.get("action_legal_flag", "true")) else 0.0,
                    "q": safe_float(row.get("q_target", row.get("reward"))),
                    "gain": safe_float(row.get("expected_gain")),
                    "risk": safe_float(row.get("expected_risk")),
                    "skip_action": 1.0 if row.get("action_name") == "SKIP_STAGE2_STABLE_ACCEPT" else 0.0,
                }
            )
        return item


def collate(items: Sequence[Dict[str, object]]) -> Dict[str, object]:
    batch: Dict[str, object] = {}
    for key in ("x", "graph_attr"):
        batch[key] = torch.stack([item[key] for item in items])  # type: ignore[index]
    for key in (
        "subtype",
        "need",
        "acceptance",
        "action",
    ):
        if key in items[0]:
            batch[key] = torch.tensor([item[key] for item in items], dtype=torch.long)
    for key in (
        "needs_action",
        "stable_accept",
        "has_positive",
        "severity",
        "legal",
        "q",
        "gain",
        "risk",
        "skip_action",
    ):
        if key in items[0]:
            batch[key] = torch.tensor([item[key] for item in items], dtype=torch.float32)
    batch["sample_id"] = [str(item.get("sample_id", "")) for item in items]
    batch["region_id"] = [str(item.get("region_id", "")) for item in items]
    return batch


class TinyMessagePassingEncoder(nn.Module):
    def __init__(self, node_dim: int, graph_attr_dim: int, hidden_dim: int = 96, dropout: float = 0.15) -> None:
        super().__init__()
        self.node_in = nn.Linear(node_dim, hidden_dim)
        self.msg = nn.Linear(hidden_dim, hidden_dim)
        self.node_out = nn.Linear(hidden_dim * 2, hidden_dim)
        self.norm = nn.LayerNorm(hidden_dim)
        self.graph_proj = nn.Sequential(nn.Linear(graph_attr_dim, hidden_dim), nn.ReLU(), nn.Linear(hidden_dim, hidden_dim))
        self.dropout = nn.Dropout(dropout)
        self.out_dim = hidden_dim * 2

    def forward(self, x: torch.Tensor, graph_attr: torch.Tensor) -> torch.Tensor:
        h = F.relu(self.node_in(x))
        # Fixed three-node local region graph: each node receives the mean message from the local context.
        context = h.mean(dim=1, keepdim=True).expand_as(h)
        h = F.relu(self.norm(self.node_out(torch.cat([h, self.msg(context)], dim=-1))))
        h = self.dropout(h)
        pooled = h.mean(dim=1)
        return torch.cat([pooled, self.graph_proj(graph_attr)], dim=-1)


class Stage2SkipAwareModel(nn.Module):
    def __init__(
        self,
        node_dim: int,
        graph_attr_dim: int,
        subtype_count: int,
        need_count: int,
        acceptance_count: int,
        action_count: int,
        hidden_dim: int = 96,
    ) -> None:
        super().__init__()
        self.encoder = TinyMessagePassingEncoder(node_dim, graph_attr_dim, hidden_dim=hidden_dim)
        self.region_body = nn.Sequential(nn.Linear(self.encoder.out_dim, hidden_dim), nn.ReLU(), nn.Dropout(0.15))
        self.subtype_head = nn.Linear(hidden_dim, subtype_count)
        self.need_head = nn.Linear(hidden_dim, need_count)
        self.acceptance_head = nn.Linear(hidden_dim, acceptance_count)
        self.needs_action_head = nn.Linear(hidden_dim, 1)
        self.stable_head = nn.Linear(hidden_dim, 1)
        self.positive_head = nn.Linear(hidden_dim, 1)
        self.severity_head = nn.Linear(hidden_dim, 1)
        self.action_embedding = nn.Embedding(action_count, hidden_dim // 2)
        self.action_body = nn.Sequential(
            nn.Linear(self.encoder.out_dim + hidden_dim // 2 + 1, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
        )
        self.q_head = nn.Linear(hidden_dim // 2, 1)
        self.gain_head = nn.Linear(hidden_dim // 2, 1)
        self.risk_head = nn.Linear(hidden_dim // 2, 1)

    def encode(self, batch: Dict[str, torch.Tensor]) -> torch.Tensor:
        return self.encoder(batch["x"], batch["graph_attr"])

    def region_forward(self, batch: Dict[str, torch.Tensor]) -> Dict[str, torch.Tensor]:
        h = self.region_body(self.encode(batch))
        return {
            "subtype": self.subtype_head(h),
            "need": self.need_head(h),
            "acceptance": self.acceptance_head(h),
            "needs_action": self.needs_action_head(h).squeeze(-1),
            "stable": self.stable_head(h).squeeze(-1),
            "has_positive": self.positive_head(h).squeeze(-1),
            "severity": torch.sigmoid(self.severity_head(h)).squeeze(-1),
        }

    def action_forward(self, batch: Dict[str, torch.Tensor]) -> Dict[str, torch.Tensor]:
        encoded = self.encode(batch)
        action_emb = self.action_embedding(batch["action"])
        legal = batch["legal"].view(-1, 1)
        h = self.action_body(torch.cat([encoded, action_emb, legal], dim=-1))
        return {
            "q": self.q_head(h).squeeze(-1),
            "gain": torch.sigmoid(self.gain_head(h)).squeeze(-1),
            "risk": torch.sigmoid(self.risk_head(h)).squeeze(-1),
        }


def batch_to_device(batch: Dict[str, object], device: torch.device) -> Dict[str, object]:
    moved: Dict[str, object] = {}
    for key, value in batch.items():
        moved[key] = value.to(device) if isinstance(value, torch.Tensor) else value
    return moved


def make_loader(rows: Sequence[Dict[str, str]], vocab: Dict[str, Dict[str, int]], kind: str, batch_size: int, shuffle: bool) -> DataLoader:
    return DataLoader(Stage2GraphDataset(rows, vocab, kind), batch_size=batch_size, shuffle=shuffle, collate_fn=collate)


def evaluate_region(model: Stage2SkipAwareModel, loader: DataLoader, device: torch.device) -> Dict[str, float]:
    model.eval()
    total = loss_sum = need_ok = stable_ok = positive_ok = 0.0
    with torch.no_grad():
        for raw in loader:
            batch = batch_to_device(raw, device)
            out = model.region_forward(batch)  # type: ignore[arg-type]
            loss = (
                F.cross_entropy(out["subtype"], batch["subtype"])  # type: ignore[index]
                + F.cross_entropy(out["need"], batch["need"])  # type: ignore[index]
                + F.cross_entropy(out["acceptance"], batch["acceptance"])  # type: ignore[index]
                + F.binary_cross_entropy_with_logits(out["needs_action"], batch["needs_action"])  # type: ignore[index]
                + F.binary_cross_entropy_with_logits(out["stable"], batch["stable_accept"])  # type: ignore[index]
                + F.binary_cross_entropy_with_logits(out["has_positive"], batch["has_positive"])  # type: ignore[index]
                + F.mse_loss(out["severity"], batch["severity"])  # type: ignore[index]
            )
            n = float(batch["x"].shape[0])  # type: ignore[index]
            total += n
            loss_sum += float(loss.item()) * n
            need_ok += float((out["need"].argmax(dim=-1) == batch["need"]).sum().item())  # type: ignore[index]
            stable_ok += float(((torch.sigmoid(out["stable"]) >= 0.5).float() == batch["stable_accept"]).sum().item())  # type: ignore[index]
            positive_ok += float(((torch.sigmoid(out["has_positive"]) >= 0.5).float() == batch["has_positive"]).sum().item())  # type: ignore[index]
    return {
        "count": total,
        "loss": loss_sum / max(total, 1.0),
        "need_accuracy": need_ok / max(total, 1.0),
        "stable_accuracy": stable_ok / max(total, 1.0),
        "positive_accuracy": positive_ok / max(total, 1.0),
    }


def evaluate_action(model: Stage2SkipAwareModel, loader: DataLoader, device: torch.device) -> Dict[str, float]:
    model.eval()
    total = loss_sum = q_abs = gain_abs = risk_abs = 0.0
    with torch.no_grad():
        for raw in loader:
            batch = batch_to_device(raw, device)
            out = model.action_forward(batch)  # type: ignore[arg-type]
            loss = (
                F.mse_loss(out["q"], batch["q"])  # type: ignore[index]
                + F.mse_loss(out["gain"], batch["gain"])  # type: ignore[index]
                + F.mse_loss(out["risk"], batch["risk"])  # type: ignore[index]
            )
            n = float(batch["x"].shape[0])  # type: ignore[index]
            total += n
            loss_sum += float(loss.item()) * n
            q_abs += float(torch.abs(out["q"] - batch["q"]).sum().item())  # type: ignore[index]
            gain_abs += float(torch.abs(out["gain"] - batch["gain"]).sum().item())  # type: ignore[index]
            risk_abs += float(torch.abs(out["risk"] - batch["risk"]).sum().item())  # type: ignore[index]
    return {
        "count": total,
        "loss": loss_sum / max(total, 1.0),
        "q_mae": q_abs / max(total, 1.0),
        "gain_mae": gain_abs / max(total, 1.0),
        "risk_mae": risk_abs / max(total, 1.0),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train Stage2 skip-aware GNN + contextual Q/RL heads.")
    parser.add_argument("--workspace-root", required=True)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--hidden-dim", type=int, default=96)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--run-tag", default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    set_seed(args.seed)
    root = Path(args.workspace_root).resolve()
    region_rows = read_tsv(root / "stage1_region_train.tsv")
    action_rows = read_tsv(root / "stage1_action_train.tsv")
    if not region_rows or not action_rows:
        raise RuntimeError("Stage2 skip-aware trainset is empty.")
    vocab = {
        "subtype": build_vocab([row.get("level2_error_subtype", "") for row in region_rows]),
        "need": build_vocab([row.get("qc_gate_repairability_status", "") for row in region_rows]),
        "acceptance": build_vocab([row.get("qc_gate_actionability_class", "") for row in region_rows]),
        "action": build_vocab([row.get("action_name", "") for row in action_rows], extra=["SKIP_STAGE2_STABLE_ACCEPT"]),
    }
    run_tag = args.run_tag or time.strftime("%Y%m%d_%H%M%S")
    run_root = root / "gnn_rl_runs" / run_tag
    run_root.mkdir(parents=True, exist_ok=True)
    write_json(
        run_root / "train_input_summary.json",
        {
            "workspace_root": str(root),
            "region_rows": len(region_rows),
            "action_rows": len(action_rows),
            "region_split_counts": Counter(row.get("split", "") for row in region_rows),
            "action_split_counts": Counter(row.get("split", "") for row in action_rows),
            "need_counts": Counter(row.get("qc_gate_repairability_status", "") for row in region_rows),
            "acceptance_counts": Counter(row.get("qc_gate_actionability_class", "") for row in region_rows),
            "action_counts": Counter(row.get("action_name", "") for row in action_rows),
        },
    )
    write_json(run_root / "vocab.json", vocab)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    region_loaders = {
        split: make_loader(split_rows(region_rows, split), vocab, "region", args.batch_size, split == "train")
        for split in ("train", "val", "test")
    }
    action_loaders = {
        split: make_loader(split_rows(action_rows, split), vocab, "action", args.batch_size, split == "train")
        for split in ("train", "val", "test")
    }
    sample = Stage2GraphDataset(region_rows[:1], vocab, "region")[0]
    model = Stage2SkipAwareModel(
        node_dim=int(sample["x"].shape[-1]),  # type: ignore[index]
        graph_attr_dim=int(sample["graph_attr"].shape[-1]),  # type: ignore[index]
        subtype_count=len(vocab["subtype"]),
        need_count=len(vocab["need"]),
        acceptance_count=len(vocab["acceptance"]),
        action_count=len(vocab["action"]),
        hidden_dim=args.hidden_dim,
    ).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    best_val = float("inf")
    history: List[Dict[str, float]] = []
    print(json.dumps({"event": "stage2_skipaware_start", "run_root": str(run_root), "device": str(device)}, ensure_ascii=False), flush=True)
    for epoch in range(1, args.epochs + 1):
        model.train()
        start = time.time()
        region_seen = action_seen = 0
        region_loss_sum = action_loss_sum = 0.0
        for raw in region_loaders["train"]:
            batch = batch_to_device(raw, device)
            optimizer.zero_grad(set_to_none=True)
            out = model.region_forward(batch)  # type: ignore[arg-type]
            loss = (
                F.cross_entropy(out["subtype"], batch["subtype"])  # type: ignore[index]
                + F.cross_entropy(out["need"], batch["need"])  # type: ignore[index]
                + F.cross_entropy(out["acceptance"], batch["acceptance"])  # type: ignore[index]
                + F.binary_cross_entropy_with_logits(out["needs_action"], batch["needs_action"])  # type: ignore[index]
                + F.binary_cross_entropy_with_logits(out["stable"], batch["stable_accept"])  # type: ignore[index]
                + F.binary_cross_entropy_with_logits(out["has_positive"], batch["has_positive"])  # type: ignore[index]
                + F.mse_loss(out["severity"], batch["severity"])  # type: ignore[index]
            )
            loss.backward()
            optimizer.step()
            n = batch["x"].shape[0]  # type: ignore[index]
            region_seen += n
            region_loss_sum += float(loss.item()) * n
        for raw in action_loaders["train"]:
            batch = batch_to_device(raw, device)
            optimizer.zero_grad(set_to_none=True)
            out = model.action_forward(batch)  # type: ignore[arg-type]
            loss = F.mse_loss(out["q"], batch["q"]) + F.mse_loss(out["gain"], batch["gain"]) + F.mse_loss(out["risk"], batch["risk"])  # type: ignore[index]
            loss.backward()
            optimizer.step()
            n = batch["x"].shape[0]  # type: ignore[index]
            action_seen += n
            action_loss_sum += float(loss.item()) * n
        val_region = evaluate_region(model, region_loaders["val"], device)
        val_action = evaluate_action(model, action_loaders["val"], device)
        val_total = val_region["loss"] + val_action["loss"]
        row = {
            "epoch": epoch,
            "elapsed_sec": round(time.time() - start, 2),
            "train_region_loss": region_loss_sum / max(region_seen, 1),
            "train_action_loss": action_loss_sum / max(action_seen, 1),
            **{f"val_region_{key}": value for key, value in val_region.items()},
            **{f"val_action_{key}": value for key, value in val_action.items()},
            "val_total_loss": val_total,
        }
        history.append(row)
        write_json(run_root / "history.json", history)
        torch.save({"model_state": model.state_dict(), "vocab": vocab, "epoch": epoch, "history": history}, run_root / "checkpoint.pt")
        if val_total <= best_val:
            best_val = val_total
            torch.save({"model_state": model.state_dict(), "vocab": vocab, "epoch": epoch, "history": history}, run_root / "best_model.pt")
        print(json.dumps({"event": "epoch_complete", **row, "best_val": best_val}, ensure_ascii=False), flush=True)
    test_region = evaluate_region(model, region_loaders["test"], device)
    test_action = evaluate_action(model, action_loaders["test"], device)
    write_json(run_root / "final_metrics.json", {"test_region": test_region, "test_action": test_action, "best_val": best_val})
    print(json.dumps({"event": "stage2_skipaware_done", "run_root": str(run_root), "best_val": best_val}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()


