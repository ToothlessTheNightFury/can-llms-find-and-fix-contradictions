#!/usr/bin/env python3
"""
train_modernbert.py -- Script (ii): fine-tune ModernBERT to label every sentence of a document
CONTRADICTION / NO_CONTRADICTION.

Model
  One forward pass per document. ModernBERT encodes the whole document (all ContraDoc
  documents fit in its 8,192-token window); token vectors inside each sentence are
  mean-pooled; a linear head gives P(CONTRADICTION) per sentence. Any number of sentences
  per document (0, 1, 2, 4, ...) can be positive.

Training
  * Weighted binary cross-entropy (pos_weight = #negative / #positive sentences in train).
  * Documents with labels_complete=False (contradiction partner unknown) are skipped.
  * Model selection on validation average precision (sentence level); the decision threshold
    is then tuned on validation to maximise sentence-level F1 and saved with the model.
  * --train_fraction trains on a subset of training *groups* for a learning curve.

Runs
  base_full_1  trained on data_clean (cleaning v1). Superseded: v1 data still had document-level
               source markers (CNN datelines, "E-mail to a friend" footers, paragraph breaks)
               that let the model tell contradictory from clean documents without reading.
  base_full_2  trained on data_clean_v2 (cleaning v2, markers removed) from plain ModernBERT-base.
  base_full_3  same data, but the encoder starts from tasksource/ModernBERT-base-nli (ModernBERT-base
               fine-tuned on MNLI, ANLI, doc-nli and other NLI tasks). Current default.

  Model loading: a local copy in models/<name> (e.g. models/ModernBERT-base-nli) is used if it
  exists, so a manually downloaded model works offline. Otherwise the model is downloaded from
  Hugging Face; if that fails, the script prints how to download it by hand.

  Each run is saved to its own folder; an existing run is never overwritten unless --overwrite
  is given. The run records which cleaned data (and cleaning version) it was trained on, and the
  test script evaluates on that same data by default.

Usage
  python train_modernbert.py                                    # -> runs/base_full_3 on data_clean_v2
  python train_modernbert.py --model_name answerdotai/ModernBERT-base --out_dir runs/base_full_2
  python train_modernbert.py --out_dir runs/nli_frac25 --train_fraction 0.25

Requires: torch, transformers>=4.48, scikit-learn, numpy
"""
import argparse
import bisect
import json
import math
import random
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import average_precision_score, precision_recall_curve
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

LABEL_NAMES = ["NO_CONTRADICTION", "CONTRADICTION"]


# --------------------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------------------

def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def encode_doc(doc, tokenizer, max_len):
    """Tokenise a document and map each token to the sentence that contains it.
    Returns dict with input_ids, token_sent (-1 = special/whitespace token), labels, sent_has_tokens."""
    enc = tokenizer(doc["text"], return_offsets_mapping=True, truncation=True,
                    max_length=max_len, add_special_tokens=True)
    starts = [s["start"] for s in doc["sentences"]]
    ends = [s["end"] for s in doc["sentences"]]
    token_sent = []
    for a, b in enc["offset_mapping"]:
        if b <= a:                                   # special token
            token_sent.append(-1)
            continue
        c = b - 1                                    # last char of the token: never a leading space
        i = bisect.bisect_right(starts, c) - 1
        token_sent.append(i if i >= 0 and c < ends[i] else -1)
    n = len(doc["sentences"])
    has_tok = [False] * n
    for i in token_sent:
        if i >= 0:
            has_tok[i] = True
    return {
        "id": doc["id"],
        "input_ids": enc["input_ids"],
        "token_sent": token_sent,
        "labels": [float(s["label"]) for s in doc["sentences"]],
        "sent_has_tokens": has_tok,
        "truncated_sentences": n - sum(has_tok),
    }


def collate(batch, pad_id):
    B = len(batch)
    T = max(len(x["input_ids"]) for x in batch)
    S = max(len(x["labels"]) for x in batch)
    input_ids = torch.full((B, T), pad_id, dtype=torch.long)
    attn = torch.zeros((B, T), dtype=torch.long)
    token_sent = torch.full((B, T), -1, dtype=torch.long)
    labels = torch.zeros((B, S))
    sent_mask = torch.zeros((B, S), dtype=torch.bool)
    for b, x in enumerate(batch):
        t, s = len(x["input_ids"]), len(x["labels"])
        input_ids[b, :t] = torch.tensor(x["input_ids"])
        attn[b, :t] = 1
        token_sent[b, :t] = torch.tensor(x["token_sent"])
        labels[b, :s] = torch.tensor(x["labels"])
        sent_mask[b, :s] = torch.tensor(x["sent_has_tokens"])
    return {"input_ids": input_ids, "attention_mask": attn, "token_sent": token_sent,
            "labels": labels, "sent_mask": sent_mask}


def sample_train_fraction(docs, fraction, seed):
    """Keep whole groups (base documents) until `fraction` of the documents is reached."""
    if fraction >= 1.0:
        return docs
    groups = {}
    for d in docs:
        groups.setdefault(d["group_id"], []).append(d)
    gids = sorted(groups)
    random.Random(seed).shuffle(gids)
    target = fraction * len(docs)
    kept = []
    for g in gids:
        if len(kept) >= target:
            break
        kept.extend(groups[g])
    return kept


# --------------------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------------------

class SentenceContradictionModel(nn.Module):
    def __init__(self, encoder, dropout=0.1):
        super().__init__()
        self.encoder = encoder
        hidden = encoder.config.hidden_size
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(hidden, 1))

    def forward(self, input_ids, attention_mask, token_sent, n_sents):
        h = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        B, T, D = h.shape
        h = h.float()
        valid = token_sent >= 0
        flat_idx = (torch.arange(B, device=h.device).unsqueeze(1) * n_sents + token_sent.clamp(min=0))[valid]
        sums = torch.zeros(B * n_sents, D, device=h.device).index_add_(0, flat_idx, h[valid])
        counts = torch.zeros(B * n_sents, device=h.device).index_add_(
            0, flat_idx, torch.ones_like(flat_idx, dtype=torch.float))
        pooled = sums / counts.clamp(min=1).unsqueeze(1)
        return self.head(pooled).view(B, n_sents)          # logits


def build_model(model_name_or_path, attn_impl, dropout, grad_ckpt=False):
    kwargs = {}
    if attn_impl:
        kwargs["attn_implementation"] = attn_impl
    encoder = AutoModel.from_pretrained(model_name_or_path, **kwargs)
    if grad_ckpt:
        encoder.gradient_checkpointing_enable()
    return SentenceContradictionModel(encoder, dropout)


def save_model(model, tokenizer, out_dir, run_config):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    model.encoder.save_pretrained(out_dir / "encoder")
    tokenizer.save_pretrained(out_dir / "encoder")
    torch.save(model.head.state_dict(), out_dir / "head.pt")
    json.dump(run_config, open(out_dir / "run_config.json", "w"), indent=2)


def load_model(run_dir, device, attn_impl=None):
    run_dir = Path(run_dir)
    cfg = json.load(open(run_dir / "run_config.json"))
    model = build_model(run_dir / "encoder", attn_impl or cfg.get("attn_implementation"), cfg.get("dropout", 0.1))
    model.head.load_state_dict(torch.load(run_dir / "head.pt", map_location="cpu"))
    tokenizer = AutoTokenizer.from_pretrained(run_dir / "encoder")
    return model.to(device).eval(), tokenizer, cfg


MODEL_FILES = ["config.json", "model.safetensors", "special_tokens_map.json",
               "tokenizer.json", "tokenizer_config.json"]


def resolve_model_source(model_name, models_dir):
    """Prefer a manually downloaded copy in <models_dir>/<repo name>; else use the name as given."""
    if Path(model_name).is_dir():
        print(f"model: local folder {model_name}")
        return model_name
    local = Path(models_dir) / model_name.split("/")[-1]
    if (local / "config.json").exists() and (local / "model.safetensors").exists():
        print(f"model: using local copy {local} (for {model_name})")
        return str(local)
    print(f"model: {model_name} from Hugging Face (cached after the first download)")
    return model_name


def download_help(model_name, models_dir, err):
    folder = Path(models_dir) / model_name.split("/")[-1]
    files = "\n".join(f"    - {f}" for f in MODEL_FILES)
    return (f"\nCould not load {model_name}: {type(err).__name__}: {str(err)[:300]}\n\n"
            f"If you are rate limited or offline, download the model by hand:\n"
            f"  1. Open https://huggingface.co/{model_name}/tree/main\n"
            f"  2. Download these files into the folder {folder}:\n{files}\n"
            f"  3. Run the same command again; the local copy is used automatically.\n"
            f"(If HF_HUB_OFFLINE=1 is set and the model was never downloaded, the automatic download cannot run.)")


# --------------------------------------------------------------------------------------
# Prediction / validation
# --------------------------------------------------------------------------------------

def autocast_ctx(device, use_bf16):
    if use_bf16 and device.type == "cuda":
        return torch.autocast(device_type="cuda", dtype=torch.bfloat16)
    return torch.autocast(device_type="cpu", enabled=False)


@torch.no_grad()
def predict(model, encoded, device, pad_id, use_bf16, batch_size=1):
    """Return {doc_id: np.array of P(CONTRADICTION) per sentence}. Sentences cut off by
    truncation get probability 0."""
    model.eval()
    out = {}
    for i in range(0, len(encoded), batch_size):
        chunk = encoded[i:i + batch_size]
        batch = collate(chunk, pad_id)
        S = batch["labels"].shape[1]
        with autocast_ctx(device, use_bf16):
            logits = model(batch["input_ids"].to(device), batch["attention_mask"].to(device),
                           batch["token_sent"].to(device), S)
        probs = torch.sigmoid(logits.float()).cpu().numpy()
        for b, x in enumerate(chunk):
            p = probs[b, :len(x["labels"])].copy()
            p[~np.array(x["sent_has_tokens"])] = 0.0
            out[x["id"]] = p
    return out


def best_f1_threshold(y, p):
    prec, rec, thr = precision_recall_curve(y, p)
    f1 = 2 * prec * rec / np.clip(prec + rec, 1e-12, None)
    k = int(np.nanargmax(f1[:-1])) if len(thr) else 0
    return (float(thr[k]) if len(thr) else 0.5), float(f1[k])


def sentence_arrays(docs, probs, complete_only=True):
    y, p = [], []
    for d in docs:
        if complete_only and not d["labels_complete"]:
            continue
        y.extend(s["label"] for s in d["sentences"])
        p.extend(probs[d["id"]].tolist())
    return np.array(y), np.array(p)


def validate(model, val_docs, val_enc, device, pad_id, use_bf16):
    probs = predict(model, val_enc, device, pad_id, use_bf16)
    y, p = sentence_arrays(val_docs, probs)
    ap = float(average_precision_score(y, p)) if y.sum() else 0.0
    thr, f1 = best_f1_threshold(y, p) if y.sum() else (0.5, 0.0)
    return {"val_ap": ap, "val_best_f1": f1, "val_best_threshold": thr}


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data_dir", default="data_clean_v2")
    ap.add_argument("--out_dir", default="runs/base_full_3")
    ap.add_argument("--overwrite", action="store_true", help="allow replacing an existing run in --out_dir")
    ap.add_argument("--model_name", default="tasksource/ModernBERT-base-nli",
                    help="HF id or local folder. For an HF id, models/<name> is used if it exists.")
    ap.add_argument("--models_dir", default="models", help="where to look for manually downloaded models")
    ap.add_argument("--max_len", type=int, default=8192)
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--patience", type=int, default=3, help="early stopping on val AP (epochs)")
    ap.add_argument("--batch_size", type=int, default=1, help="documents per forward pass")
    ap.add_argument("--grad_accum", type=int, default=8)
    ap.add_argument("--lr", type=float, default=3e-5, help="encoder learning rate")
    ap.add_argument("--head_lr", type=float, default=1e-4)
    ap.add_argument("--weight_decay", type=float, default=0.01)
    ap.add_argument("--warmup_ratio", type=float, default=0.1)
    ap.add_argument("--dropout", type=float, default=0.1)
    ap.add_argument("--pos_weight", type=float, default=None, help="default: #neg/#pos train sentences")
    ap.add_argument("--train_fraction", type=float, default=1.0, help="learning-curve subset of train groups")
    ap.add_argument("--attn_implementation", default="sdpa", choices=["sdpa", "eager", "flash_attention_2"])
    ap.add_argument("--grad_checkpointing", action="store_true", help="saves memory (useful for -large)")
    ap.add_argument("--no_bf16", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--max_train_docs", type=int, default=None, help="debug: cap training documents")
    args = ap.parse_args()

    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_bf16 = (not args.no_bf16) and device.type == "cuda" and torch.cuda.is_bf16_supported()
    print(f"device={device} bf16={use_bf16}")

    out_dir = Path(args.out_dir)
    if (out_dir / "run_config.json").exists() and not args.overwrite:
        raise SystemExit(f"{out_dir} already holds a trained run. Pick a new --out_dir "
                         f"(e.g. runs/base_full_3) or pass --overwrite.")

    data = Path(args.data_dir)
    report_path = data / "cleaning_report.json"
    report = json.load(open(report_path)) if report_path.exists() else {}
    cleaning_version = report.get("cleaning_version", 1)
    if cleaning_version < 2:
        print(f"WARNING: {data} was made by cleaning v{cleaning_version}, which leaves document-level "
              "source markers in place. Re-run clean_contradoc.py (v2) and train on its output.")
    print(f"data: {data} (cleaning v{cleaning_version})")
    train_all = load_jsonl(data / "train.jsonl")
    val_docs = load_jsonl(data / "val.jsonl")
    train_docs = [d for d in train_all if d["labels_complete"]]
    train_docs = sample_train_fraction(train_docs, args.train_fraction, args.seed)
    if args.max_train_docs:
        train_docs = train_docs[:args.max_train_docs]
    print(f"train docs: {len(train_docs)} (of {len(train_all)}; incomplete-label docs skipped), val docs: {len(val_docs)}")

    model_source = resolve_model_source(args.model_name, args.models_dir)
    try:
        tokenizer = AutoTokenizer.from_pretrained(model_source)
    except Exception as e:                                   # network / rate limit / not cached
        raise SystemExit(download_help(args.model_name, args.models_dir, e))
    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else 0
    train_enc = [encode_doc(d, tokenizer, args.max_len) for d in train_docs]
    val_enc = [encode_doc(d, tokenizer, args.max_len) for d in val_docs]
    lens = [len(x["input_ids"]) for x in train_enc + val_enc]
    trunc = sum(x["truncated_sentences"] for x in train_enc + val_enc)
    print(f"tokens/doc: mean {np.mean(lens):.0f}, max {max(lens)}; sentences lost to truncation: {trunc}")

    n_pos = sum(sum(x["labels"]) for x in train_enc)
    n_neg = sum(len(x["labels"]) for x in train_enc) - n_pos
    pos_weight = args.pos_weight if args.pos_weight is not None else n_neg / max(n_pos, 1)
    print(f"train sentences: {int(n_pos)} CONTRADICTION / {int(n_neg)} NO_CONTRADICTION -> pos_weight {pos_weight:.2f}")

    try:
        model = build_model(model_source, args.attn_implementation, args.dropout, args.grad_checkpointing).to(device)
    except OSError as e:
        raise SystemExit(download_help(args.model_name, args.models_dir, e))
    no_decay = lambda n: n.endswith("bias") or "norm" in n.lower()
    optim = torch.optim.AdamW([
        {"params": [p for n, p in model.encoder.named_parameters() if not no_decay(n)],
         "lr": args.lr, "weight_decay": args.weight_decay},
        {"params": [p for n, p in model.encoder.named_parameters() if no_decay(n)],
         "lr": args.lr, "weight_decay": 0.0},
        {"params": model.head.parameters(), "lr": args.head_lr, "weight_decay": 0.0},
    ])
    steps_per_epoch = math.ceil(len(train_enc) / args.batch_size / args.grad_accum)
    total_steps = steps_per_epoch * args.epochs
    sched = get_linear_schedule_with_warmup(optim, int(args.warmup_ratio * total_steps), total_steps)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(pos_weight, device=device), reduction="sum")

    out_dir.mkdir(parents=True, exist_ok=True)
    run_config = {**vars(args), "model_source": str(model_source), "run_name": out_dir.name, "data_dir": str(data.resolve()),
                  "cleaning_version": cleaning_version, "leak_audit": report.get("leak_audit"),
                  "pos_weight_used": pos_weight, "n_train_docs": len(train_docs),
                  "label_names": LABEL_NAMES, "history": []}
    best_ap, bad_epochs = -1.0, 0

    for epoch in range(1, args.epochs + 1):
        model.train()
        order = list(range(len(train_enc)))
        random.shuffle(order)
        t0, running, n_sent_seen = time.time(), 0.0, 0
        optim.zero_grad(set_to_none=True)
        n_batches = math.ceil(len(order) / args.batch_size)
        for bi in range(n_batches):
            chunk = [train_enc[i] for i in order[bi * args.batch_size:(bi + 1) * args.batch_size]]
            batch = collate(chunk, pad_id)
            S = batch["labels"].shape[1]
            with autocast_ctx(device, use_bf16):
                logits = model(batch["input_ids"].to(device), batch["attention_mask"].to(device),
                               batch["token_sent"].to(device), S)
            mask = batch["sent_mask"].to(device)
            labels = batch["labels"].to(device)
            n_valid = mask.sum().clamp(min=1)
            loss = loss_fn(logits.float()[mask], labels[mask]) / n_valid
            (loss / args.grad_accum).backward()
            running += loss.item() * n_valid.item()
            n_sent_seen += n_valid.item()
            if (bi + 1) % args.grad_accum == 0 or bi + 1 == n_batches:
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optim.step(); sched.step(); optim.zero_grad(set_to_none=True)
            if (bi + 1) % 50 == 0:
                print(f"  epoch {epoch} batch {bi + 1}/{n_batches} loss {running / n_sent_seen:.4f}", flush=True)

        val = validate(model, val_docs, val_enc, device, pad_id, use_bf16)
        rec = {"epoch": epoch, "train_loss": running / max(n_sent_seen, 1), **val,
               "seconds": round(time.time() - t0, 1)}
        run_config["history"].append(rec)
        print(json.dumps(rec), flush=True)

        if val["val_ap"] > best_ap:
            best_ap, bad_epochs = val["val_ap"], 0
            run_config.update({"best_epoch": epoch, "threshold": val["val_best_threshold"],
                               "val_ap": val["val_ap"], "val_f1_at_threshold": val["val_best_f1"]})
            save_model(model, tokenizer, out_dir, run_config)
            print(f"  saved best model (val AP {best_ap:.4f}, threshold {val['val_best_threshold']:.3f})")
        else:
            bad_epochs += 1
            json.dump(run_config, open(out_dir / "run_config.json", "w"), indent=2)
            if bad_epochs >= args.patience:
                print("early stopping")
                break

    print(f"done. best epoch {run_config.get('best_epoch')} val AP {best_ap:.4f} -> {out_dir}")


if __name__ == "__main__":
    main()