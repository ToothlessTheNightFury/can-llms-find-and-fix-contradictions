#!/usr/bin/env python3
"""
test_modernbert.py -- Script (iii): evaluate a trained ModernBERT sentence classifier on ContraDoc.

Metrics (written to <out>/metrics.json and printed)
  Sentence level   precision / recall / F1 at the saved threshold, AUROC, average precision.
                   Computed on documents whose labels are complete.
  Detect           a document is CONTRADICTION if any sentence passes the threshold
                   (accuracy, P/R/F1); AUROC of the document's max sentence probability.
  All found        share of positive documents (complete labels) where every contradicting
                   sentence passes the threshold; exact-set match rate.
  Localize         evidence-only top-1 / top-3 accuracy (is the edited sentence ranked first /
                   in the top 3?), plus "any contradicting sentence ranked first".
  Breakdowns       by doc_type, contra_type, scope, contra_plug.
  Bootstrap        95% intervals, resampling documents (default 1000 resamples).
  Spacing-only     the formatting-artefact baseline on the same split, for comparison.

Per-sentence predictions go to <out>/predictions.jsonl for error analysis.

Usage
  python test_modernbert.py --run_dir runs/base_full_2 --split test
  (--data_dir defaults to the cleaned data the run was trained on, read from run_config.json)
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import average_precision_score, roc_auc_score

from train_modernbert import LABEL_NAMES, encode_doc, load_jsonl, load_model, predict


# --------------------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------------------

def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def safe_auc(y, s):
    y = np.asarray(y)
    return float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) else float("nan")


def safe_ap(y, s):
    y = np.asarray(y)
    return float(average_precision_score(y, s)) if y.sum() else float("nan")


def compute_metrics(docs, probs, thr, scores_key="prob"):
    """All metrics for a list of documents. probs: {doc_id: per-sentence scores}."""
    m = {"n_docs": len(docs), "n_pos_docs": sum(d["source"] == "pos" for d in docs)}

    # sentence level (complete labels only)
    ys, ps = [], []
    for d in docs:
        if d["labels_complete"]:
            ys.extend(s["label"] for s in d["sentences"])
            ps.extend(probs[d["id"]])
    ys, ps = np.array(ys), np.array(ps)
    if len(ys):
        pred = ps >= thr
        p, r, f = prf(int((pred & (ys == 1)).sum()), int((pred & (ys == 0)).sum()), int((~pred & (ys == 1)).sum()))
        m.update({"sent_precision": p, "sent_recall": r, "sent_f1": f,
                  "sent_auroc": safe_auc(ys, ps), "sent_ap": safe_ap(ys, ps), "n_sentences": int(len(ys)),
                  "n_pos_sentences": int(ys.sum())})

    # document level detect
    dy = np.array([d["source"] == "pos" for d in docs])
    dmax = np.array([float(np.max(probs[d["id"]])) if len(probs[d["id"]]) else 0.0 for d in docs])
    dpred = dmax >= thr
    p, r, f = prf(int((dpred & dy).sum()), int((dpred & ~dy).sum()), int((~dpred & dy).sum()))
    m.update({"detect_accuracy": float((dpred == dy).mean()) if len(dy) else float("nan"),
              "detect_precision": p, "detect_recall": r, "detect_f1": f,
              "detect_auroc": safe_auc(dy, dmax)})
    neg = ~dy
    if neg.any():
        m["neg_doc_false_alarm_rate"] = float(dpred[neg].mean())

    # all found / exact set (complete positive docs)
    allf, exact, n_c = 0, 0, 0
    top1, top3, top1_any, n_pos = 0, 0, 0, 0
    for d in docs:
        if d["source"] != "pos":
            continue
        pr = np.asarray(probs[d["id"]])
        gold = np.array([s["label"] for s in d["sentences"]], dtype=bool)
        ev = np.array([s["is_evidence"] for s in d["sentences"]], dtype=bool)
        if d["labels_complete"]:
            n_c += 1
            allf += bool((pr[gold] >= thr).all())
            exact += bool(((pr >= thr) == gold).all())
        order = np.argsort(-pr, kind="stable")
        n_pos += 1
        top1 += bool(ev[order[:1]].any())
        top3 += bool(ev[order[:3]].any())
        top1_any += bool(gold[order[:1]].any())
    if n_c:
        m.update({"all_found_rate": allf / n_c, "exact_set_rate": exact / n_c})
    if n_pos:
        m.update({"localize_top1": top1 / n_pos, "localize_top3": top3 / n_pos,
                  "top1_is_any_contradiction": top1_any / n_pos})
    return m


def bootstrap(docs, probs, thr, n_boot, seed, keys):
    rng = np.random.default_rng(seed)
    vals = defaultdict(list)
    n = len(docs)
    for _ in range(n_boot):
        sample = [docs[i] for i in rng.integers(0, n, n)]
        m = compute_metrics(sample, probs, thr)
        for k in keys:
            if k in m and not np.isnan(m[k]):
                vals[k].append(m[k])
    return {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in vals.items() if v}


def breakdowns(docs, probs, thr):
    out = {}
    fields = {"doc_type": lambda d: [d["doc_type"]],
              "contra_type": lambda d: d.get("contra_type") or [],
              "scope": lambda d: d.get("scope") or [],
              "contra_plug": lambda d: [d["contra_plug"]] if d.get("contra_plug") else []}
    keep = ["n_docs", "n_pos_docs", "sent_f1", "sent_recall", "detect_f1", "detect_recall",
            "neg_doc_false_alarm_rate", "all_found_rate", "localize_top1", "localize_top3"]
    for field, get in fields.items():
        buckets = defaultdict(list)
        for d in docs:
            for v in get(d):
                buckets[v].append(d)
        out[field] = {}
        for v, ds in sorted(buckets.items()):
            m = compute_metrics(ds, probs, thr)
            out[field][v] = {k: m[k] for k in keep if k in m}
    return out


def spacing_baseline(docs):
    """Formatting-artefact baseline: flag sentences next to a repaired boundary."""
    probs = {d["id"]: np.array([1.0 if s["had_artifact"] else 0.0 for s in d["sentences"]]) for d in docs}
    m = compute_metrics(docs, probs, 0.5)
    return {k: m[k] for k in ("sent_precision", "sent_recall", "sent_f1", "detect_accuracy", "detect_f1")}


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------

def fmt(x):
    return f"{x:.3f}" if isinstance(x, float) else str(x)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run_dir", required=True, help="output dir of train_modernbert.py")
    ap.add_argument("--data_dir", default=None,
                    help="default: the data_dir recorded in the run's run_config.json")
    ap.add_argument("--split", default="test", choices=["test", "val", "train"])
    ap.add_argument("--out_dir", default=None, help="default: <run_dir>/eval_<split>")
    ap.add_argument("--threshold", type=float, default=None, help="override the threshold tuned on val")
    ap.add_argument("--bootstrap", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--attn_implementation", default=None)
    ap.add_argument("--no_bf16", action="store_true")
    args = ap.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_bf16 = (not args.no_bf16) and device.type == "cuda" and torch.cuda.is_bf16_supported()
    model, tokenizer, cfg = load_model(args.run_dir, device, args.attn_implementation)
    thr = args.threshold if args.threshold is not None else cfg["threshold"]
    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else 0

    data_dir = Path(args.data_dir or cfg.get("data_dir", "data_clean"))
    if not (data_dir / f"{args.split}.jsonl").exists():
        raise SystemExit(f"cannot find {data_dir / (args.split + '.jsonl')}; pass --data_dir")
    print(f"evaluating {Path(args.run_dir).name} on {data_dir} ({args.split})")
    docs = load_jsonl(data_dir / f"{args.split}.jsonl")
    enc = [encode_doc(d, tokenizer, cfg["max_len"]) for d in docs]
    trunc = sum(x["truncated_sentences"] for x in enc)
    probs = predict(model, enc, device, pad_id, use_bf16)

    overall = compute_metrics(docs, probs, thr)
    ci_keys = ["sent_precision", "sent_recall", "sent_f1", "sent_auroc", "sent_ap", "detect_accuracy",
               "detect_f1", "detect_auroc", "all_found_rate", "localize_top1", "localize_top3"]
    ci = bootstrap(docs, probs, thr, args.bootstrap, args.seed, ci_keys) if args.bootstrap else {}
    results = {
        "run_dir": str(args.run_dir), "data_dir": str(data_dir), "split": args.split, "threshold": thr,
        "cleaning_version": cfg.get("cleaning_version", 1),
        "sentences_lost_to_truncation": trunc,
        "overall": overall, "bootstrap_95ci": ci,
        "breakdowns": breakdowns(docs, probs, thr),
        "spacing_only_baseline": spacing_baseline(docs),
    }

    out = Path(args.out_dir or Path(args.run_dir) / f"eval_{args.split}")
    out.mkdir(parents=True, exist_ok=True)
    json.dump(results, open(out / "metrics.json", "w"), indent=2)
    with open(out / "predictions.jsonl", "w", encoding="utf-8") as f:
        for d in docs:
            pr = probs[d["id"]]
            f.write(json.dumps({
                "id": d["id"], "source": d["source"], "doc_type": d["doc_type"],
                "contra_type": d.get("contra_type"), "scope": d.get("scope"),
                "labels_complete": d["labels_complete"],
                "sentences": [{"i": i, "text": s["text"], "prob": round(float(pr[i]), 5),
                               "pred": LABEL_NAMES[int(pr[i] >= thr)], "gold": LABEL_NAMES[s["label"]],
                               "is_evidence": s["is_evidence"], "is_ref": s["is_ref"]}
                              for i, s in enumerate(d["sentences"])],
            }, ensure_ascii=False) + "\n")

    print(f"\n== {args.split} split: {len(docs)} docs, threshold {thr:.3f} ==")
    for k, v in overall.items():
        lo_hi = ci.get(k)
        print(f"  {k:28s} {fmt(v):>8s}" + (f"   [{lo_hi[0]:.3f}, {lo_hi[1]:.3f}]" if lo_hi else ""))
    print("\n  spacing-only baseline:", {k: round(v, 3) for k, v in results["spacing_only_baseline"].items()})
    print("\n  by doc_type:")
    for v, m in results["breakdowns"]["doc_type"].items():
        print(f"    {v:8s} " + "  ".join(f"{k}={fmt(x)}" for k, x in m.items()))
    print(f"\nWrote {out}/metrics.json and predictions.jsonl")


if __name__ == "__main__":
    main()