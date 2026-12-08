#!/usr/bin/env python3
"""
compare_models.py -- score the frontier LLMs and ModernBERT on the same test documents,
compare them, and draw the figures for the paper.

Inputs
  --items       benchmark/test_items.jsonl  (gold labels; from build_llm_benchmark.py)
  --results     results/                    (one <model>.jsonl per LLM; from run_llm_benchmark.py)
  --modernbert  NAME=predictions.jsonl      (repeatable; from test_modernbert.py)

Every system is scored with the same definitions
  Detect     document verdict (accuracy, P/R/F1) and AUROC of the document score
             (LLM: stated confidence; ModernBERT: highest sentence probability). Also reported
             for wiki+story only, because news Detect is confounded by article era.
  Sentence   P/R/F1 of flagged sentences, AP / AUROC of sentence scores (complete-label docs).
  Localize   top-1 / top-3: is the edited (evidence) sentence ranked first / in the top 3?
             Ties (e.g. sentences an LLM did not list) are broken at random in expectation.
  Breakdowns Insert vs Replace, contradiction type, scope, document type.
  CIs        bootstrap over documents; paired bootstrap of every system against the reference
             (default base_full_3) on the same resampled documents.
  Repair     in-call (the model's own YES answers) and oracle (told which sentence):
             right sentence targeted, delete vs edit, and for Replace edits with a recovered
             original: exact match, character similarity, key-word recovery, words changed
             (over-editing) and length change. Quoted examples are exported for qualitative
             analysis (repair_examples.md / .csv).

Sibling negatives: clean-labelled documents with numeric IDs (versions of a contradictory
document's base text). Some contain real GPT-made contradictions, so Detect is also reported
without them, and every system's verdict on them goes to sibling_negatives.csv for hand audit.

Outputs in --out_dir: summary.md, summary.csv, breakdowns.csv, repair_summary.csv, sibling_negatives.csv,
repair_examples.md, repair_examples.csv, cost.csv, metrics.json, fig_*.png

Usage
  python compare_models.py --items benchmark/test_items.jsonl --results results \
      --modernbert base_full_3=runs/base_full_3/eval_test/predictions.jsonl \
      --modernbert base_full_2=runs/base_full_2/eval_test/predictions.jsonl
"""
import argparse
import csv
import json
import math
import random
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

LLM_ORDER = ["gemini-4-carbon", "claude-fable-5.2", "gpt-6.2-astra", "gpt-6.2-astra-high"]
DISPLAY = {"gemini-4-carbon": "Gemini 4 Carbon", "claude-fable-5.2": "Claude Fable 5.2",
           "gpt-6.2-astra": "GPT-6.2 Astra", "gpt-6.2-astra-high": "GPT-6.2 Astra (high reasoning)",
           "base_full_3": "ModernBERT-NLI (base_full_3)",
           "base_full_2": "ModernBERT (base_full_2)", "base_full_1": "ModernBERT (base_full_1)"}
VARIANT_NAME = {"zero_shot": "zero-shot", "few_shot": "few-shot"}

# reference categorical palette (validated: light surface, adjacent CVD dE >= 11.8)
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
FIXED_SLOT = {"base_full_3": 0, "base_full_2": 1, "gemini-4-carbon": 2, "claude-fable-5.2": 3,
              "gpt-6.2-astra": 4, "base_full_1": 5, "gpt-6.2-astra-high": 6}
SEQ_BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


# --------------------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------------------

def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def load_docs(items_path):
    docs, oracle_items = {}, {}
    for it in load_jsonl(items_path):
        if it["task"] == "main" and it["doc_id"] not in docs:
            docs[it["doc_id"]] = {"id": it["doc_id"], "sentences": it["sentences"], **it["gold"]}
        if it["task"] == "oracle":
            oracle_items[it["doc_id"]] = it
    return docs, oracle_items


def entity_color(entity, used):
    if entity in FIXED_SLOT:
        return PALETTE[FIXED_SLOT[entity]]
    free = [i for i in range(len(PALETTE)) if i not in FIXED_SLOT.values() and i not in used]
    used.add(free[0] if free else 7)
    return PALETTE[free[0] if free else 7]


def modernbert_system(name, path, docs):
    recs = {r["id"]: r for r in load_jsonl(path)}
    preds = {}
    for did, d in docs.items():
        r = recs.get(did)
        if r is None:
            raise SystemExit(f"{path}: no prediction for document {did}. Was it evaluated on data_clean_v2 test?")
        if len(r["sentences"]) != d["n_sentences"]:
            raise SystemExit(f"{path}: sentence count differs for {did}; predictions come from different cleaned data.")
        p = np.array([s["prob"] for s in r["sentences"]], dtype=float)
        flag = np.array([s["pred"] == "CONTRADICTION" for s in r["sentences"]])
        preds[did] = {"doc_score": float(p.max()), "doc_pred": bool(flag.any()), "sent_score": p,
                      "sent_pred": flag, "missing": False}
    return {"name": name, "entity": name, "kind": "modernbert", "variant": None,
            "label": DISPLAY.get(name, name), "preds": preds}


def latest_ok(path):
    """Latest record per item_id (ok preferred over failures)."""
    best = {}
    for r in load_jsonl(path):
        prev = best.get(r["item_id"])
        if prev is None or r.get("status") == "ok" or prev.get("status") != "ok":
            best[r["item_id"]] = r
    return best


def llm_systems(results_dir, docs):
    systems, raw = [], {}
    files = {p.stem: p for p in Path(results_dir).glob("*.jsonl")}
    for key in [k for k in LLM_ORDER if k in files] + sorted(k for k in files if k not in LLM_ORDER):
        recs = latest_ok(files[key])
        raw[key] = recs
        for variant in ("zero_shot", "few_shot"):
            rows = {did: recs.get(f"{did}|main|{variant}") for did in docs}
            if not any(rows.values()):
                continue
            preds, failed = {}, 0
            for did, d in docs.items():
                r, n = rows[did], d["n_sentences"]
                if not r or r.get("status") != "ok":
                    failed += 1
                    preds[did] = {"doc_score": 0.5, "doc_pred": False, "sent_score": np.zeros(n),
                                  "sent_pred": np.zeros(n, bool), "missing": True, "answer": None}
                    continue
                a = r["parsed"]
                score = np.zeros(n)
                for rank, s in enumerate(a["sentences"]):
                    score[s["id"] - 1] = max(score[s["id"] - 1], s["confidence"] - 1e-6 * rank)
                flag = np.zeros(n, bool)
                if a["contradiction"] == "YES":
                    for s in a["sentences"]:
                        if s["confidence"] >= 0.5:
                            flag[s["id"] - 1] = True
                preds[did] = {"doc_score": a["confidence"], "doc_pred": a["contradiction"] == "YES",
                              "sent_score": score, "sent_pred": flag, "missing": False, "answer": a,
                              "record": r}
            mock = any(r and r.get("mock") for r in rows.values())
            attempted = {did for did, r in rows.items() if r}
            systems.append({"name": f"{key}|{variant}", "entity": key, "kind": "llm", "variant": variant,
                            "attempted": attempted,
                            "label": f"{DISPLAY.get(key, key)} · {VARIANT_NAME[variant]}",
                            "preds": preds, "n_failed": failed, "mock": mock})
    return systems, raw


# --------------------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------------------

def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def topk_hit(scores, gold_idx, k):
    """Probability that a gold sentence is in the top k when ties are broken at random."""
    if not gold_idx:
        return float("nan")
    best = max(scores[i] for i in gold_idx)
    h = int((scores > best).sum())
    if h >= k:
        return 0.0
    tied = np.flatnonzero(scores == best)
    g, m = len(tied), sum(1 for i in gold_idx if scores[i] == best)
    slots = k - h
    if slots >= g:
        return 1.0
    return 1.0 - math.comb(g - m, slots) / math.comb(g, slots)


def chance_topk(n, m, k):
    return 1.0 - math.comb(n - m, k) / math.comb(n, k) if n >= k else 1.0


def safe_auc(y, s):
    y = np.asarray(y)
    return float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) else float("nan")


def is_sibling_neg(d):
    """Clean ('neg') documents with numeric IDs are versions of a contradictory document's base
    text. Validation runs showed several of them carry GPT edits (and the same run-on/spacing
    artefacts) that do create contradictions, so their NO_CONTRADICTION label is unreliable.
    Detect is reported with and without them; they are listed for hand audit."""
    return d["source"] == "neg" and d["id"][:1].isdigit()


def per_doc_cache(system, docs):
    """Pre-compute per-document quantities so bootstrap resamples are cheap."""
    c = {}
    for did, d in docs.items():
        p = system["preds"][did]
        gold = np.zeros(d["n_sentences"], bool)
        gold[[i - 1 for i in d["contradiction_ids"]]] = True
        ev = [i - 1 for i in d["evidence_ids"]]
        e = {"y": d["contradiction"], "score": p["doc_score"], "pred": p["doc_pred"],
             "sibling_neg": is_sibling_neg(d),
             "doc_type": d["doc_type"], "complete": d["labels_complete"],
             "sent_y": gold, "sent_s": p["sent_score"], "sent_p": p["sent_pred"]}
        if d["contradiction"]:
            e["top1"] = topk_hit(p["sent_score"], ev, 1)
            e["top3"] = topk_hit(p["sent_score"], ev, 3)
            e["top1_any"] = topk_hit(p["sent_score"], list(np.flatnonzero(gold)), 1)
            if d["labels_complete"]:
                e["all_found"] = bool(p["sent_pred"][gold].all())
                e["exact_set"] = bool((p["sent_pred"] == gold).all())
        c[did] = e
    return c


def metrics_from_cache(cache, ids):
    m = {}
    es = [cache[i] for i in ids]
    y = np.array([e["y"] for e in es]); s = np.array([e["score"] for e in es]); pr = np.array([e["pred"] for e in es])
    p, r, f = prf(int((pr & y).sum()), int((pr & ~y).sum()), int((~pr & y).sum()))
    m.update({"detect_accuracy": float((pr == y).mean()), "detect_precision": p, "detect_recall": r,
              "detect_f1": f, "detect_auroc": safe_auc(y, s)})
    ws = [i for i, e in enumerate(es) if e["doc_type"] != "news"]
    m["detect_auroc_wiki_story"] = safe_auc(y[ws], s[ws]) if ws else float("nan")
    if (~y).any():
        m["false_alarm_rate"] = float(pr[~y].mean())
    sib = np.array([e["sibling_neg"] for e in es])
    keep = ~sib
    m["detect_auroc_excl_sibling_neg"] = safe_auc(y[keep], s[keep])
    ws2 = [i for i, e in enumerate(es) if e["doc_type"] != "news" and not e["sibling_neg"]]
    m["detect_auroc_wiki_story_excl_sibling_neg"] = safe_auc(y[ws2], s[ws2]) if ws2 else float("nan")
    if (~y & keep).any():
        m["false_alarm_rate_clean_neg"] = float(pr[~y & keep].mean())
    if sib.any():
        m["flag_rate_sibling_neg"] = float(pr[sib].mean())
    comp = [e for e in es if e["complete"]]
    if comp:
        sy = np.concatenate([e["sent_y"] for e in comp]); ss = np.concatenate([e["sent_s"] for e in comp])
        sp = np.concatenate([e["sent_p"] for e in comp])
        p, r, f = prf(int((sp & sy).sum()), int((sp & ~sy).sum()), int((~sp & sy).sum()))
        m.update({"sent_precision": p, "sent_recall": r, "sent_f1": f,
                  "sent_ap": float(average_precision_score(sy, ss)) if sy.any() else float("nan"),
                  "sent_auroc": safe_auc(sy, ss)})
    pos = [e for e in es if e["y"]]
    if pos:
        m["localize_top1"] = float(np.mean([e["top1"] for e in pos]))
        m["localize_top3"] = float(np.mean([e["top3"] for e in pos]))
        m["top1_any_contradiction"] = float(np.mean([e["top1_any"] for e in pos]))
        af = [e["all_found"] for e in pos if "all_found" in e]
        if af:
            m["all_found_rate"] = float(np.mean(af))
            m["exact_set_rate"] = float(np.mean([e["exact_set"] for e in pos if "exact_set" in e]))
    return m


BOOT_KEYS = ["localize_top1", "localize_top3", "detect_auroc", "detect_auroc_wiki_story",
             "detect_auroc_wiki_story_excl_sibling_neg", "detect_f1",
             "sent_ap", "sent_f1", "replace_top3", "insert_top3"]


def plug_metrics(cache, docs, ids):
    out = {}
    for plug in ("Insert", "Replace"):
        sel = [i for i in ids if docs[i]["contradiction"] and docs[i]["contra_plug"] == plug]
        if sel:
            out[f"{plug.lower()}_top1"] = float(np.mean([cache[i]["top1"] for i in sel]))
            out[f"{plug.lower()}_top3"] = float(np.mean([cache[i]["top3"] for i in sel]))
    return out


def bootstrap_all(systems, caches, docs, ref, n_boot, seed):
    ids = sorted(docs)
    rng = np.random.default_rng(seed)
    draws = {s["name"]: defaultdict(list) for s in systems}
    for _ in range(n_boot):
        sample = [ids[j] for j in rng.integers(0, len(ids), len(ids))]
        for s in systems:
            m = metrics_from_cache(caches[s["name"]], sample)
            m.update(plug_metrics(caches[s["name"]], docs, sample))
            for k in BOOT_KEYS:
                draws[s["name"]][k].append(m.get(k, float("nan")))
    ci, paired = {}, {}
    for s in systems:
        d = {k: np.array(v, float) for k, v in draws[s["name"]].items()}
        ci[s["name"]] = {k: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]
                         for k, v in d.items() if np.isfinite(v).any()}
        if ref and s["name"] != ref and ref in draws:
            paired[s["name"]] = {}
            for k in BOOT_KEYS:
                diff = d[k] - np.array(draws[ref][k], float)
                ok = np.isfinite(diff)
                if ok.any():
                    paired[s["name"]][k] = {"mean_diff": float(diff[ok].mean()),
                                            "ci": [float(np.percentile(diff[ok], 2.5)), float(np.percentile(diff[ok], 97.5))],
                                            "p_better": float((diff[ok] > 0).mean())}
    return ci, paired


def breakdowns(system, cache, docs):
    rows = []
    ids = sorted(docs)
    groups = {
        "contra_plug": lambda d: [d["contra_plug"]] if d["contradiction"] else [],
        "contra_type": lambda d: d["contra_type"] if d["contradiction"] else [],
        "scope": lambda d: d["scope"] if d["contradiction"] else [],
        "doc_type": lambda d: [d["doc_type"]],
    }
    for field, get in groups.items():
        buckets = defaultdict(list)
        for i in ids:
            for v in get(docs[i]):
                buckets[v].append(i)
        for v, sel in sorted(buckets.items()):
            m = metrics_from_cache(cache, sel)
            npos = sum(docs[i]["contradiction"] for i in sel)
            chance3 = np.mean([chance_topk(docs[i]["n_sentences"], len(docs[i]["evidence_ids"]), 3)
                               for i in sel if docs[i]["contradiction"]]) if npos else float("nan")
            rows.append({"system": system["name"], "field": field, "value": v, "n_docs": len(sel), "n_pos": npos,
                         "localize_top1": m.get("localize_top1"), "localize_top3": m.get("localize_top3"),
                         "chance_top3": chance3, "detect_auroc": m.get("detect_auroc"),
                         "detect_f1": m.get("detect_f1"), "false_alarm_rate": m.get("false_alarm_rate")})
    return rows


# --------------------------------------------------------------------------------------
# Repair
# --------------------------------------------------------------------------------------

def words(s):
    return re.findall(r"\w+(?:['’]\w+)?|[^\w\s]", (s or "").lower())


def changed_words(a, b):
    """Word-level edit size from a to b (inserted + deleted + replaced tokens)."""
    sm = SequenceMatcher(None, words(a), words(b), autojunk=False)
    return sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal")


def inserted_tokens(a, b):
    sm = SequenceMatcher(None, words(a), words(b), autojunk=False)
    wb = words(b)
    return [t for op, i1, i2, j1, j2 in sm.get_opcodes() if op in ("replace", "insert") for t in wb[j1:j2]]


def norm(s):
    return " ".join(words(s))


def score_repair(d, sid, action, repl, task, system, variant):
    rk = d["repair"] or {}
    edited_ids = rk.get("edited_sentence_ids") or d["evidence_ids"]
    edited = d["sentences"][sid - 1] if sid else None
    row = {"system": system, "variant": variant, "task": task, "doc_id": d["id"], "doc_type": d["doc_type"],
           "contra_plug": d["contra_plug"], "contra_type": "/".join(d["contra_type"]),
           "gold_action": rk.get("gold_action"), "action": action, "sentence_id": sid,
           "gold_sentence_ids": edited_ids, "target_correct": sid in edited_ids if sid else False,
           "action_correct": action == rk.get("gold_action"),
           "edited_sentence": edited, "original_sentence": rk.get("original_text"), "replacement": repl,
           "scored_edit": False}
    if (d["contra_plug"] == "Replace" and row["target_correct"] and action == "edit" and repl
            and rk.get("original_text")):
        orig = rk["original_text"]
        needed = inserted_tokens(edited, orig)
        got = inserted_tokens(edited, repl)
        row.update({
            "scored_edit": True,
            "exact_match": norm(repl) == norm(orig),
            "char_similarity": round(SequenceMatcher(None, norm(repl), norm(orig), autojunk=False).ratio(), 3),
            "key_word_recall": round(sum(1 for t in needed if t in got) / len(needed), 3) if needed else None,
            "words_changed": changed_words(edited, repl),
            "words_changed_needed": changed_words(edited, orig),
            "length_change_words": len(words(repl)) - len(words(edited)),
        })
        row["over_edit_words"] = row["words_changed"] - row["words_changed_needed"]
    return row


def repair_rows(systems, raw, docs, oracle_items):
    rows, false_repairs = [], Counter()
    for s in systems:
        if s["kind"] != "llm":
            continue
        for did, p in s["preds"].items():
            if did not in docs:
                continue
            a, d = p.get("answer"), docs[did]
            if not a or a["contradiction"] != "YES" or a["repair"]["action"] == "none":
                continue
            if not d["contradiction"]:
                false_repairs[s["name"]] += 1
                continue
            rp = a["repair"]
            rows.append(score_repair(d, rp["sentence_id"], rp["action"], rp["replacement"], "in_call",
                                     s["entity"], s["variant"]))
    for key, recs in raw.items():
        for did in oracle_items:
            r = recs.get(f"{did}|oracle|zero_shot")
            if r and r.get("status") == "ok":
                a = r["parsed"]
                rows.append(score_repair(docs[did], a["sentence_id"], a["action"], a["replacement"], "oracle",
                                         key, "zero_shot"))
    return rows, false_repairs


def repair_summary(rows, systems, docs, oracle_items, raw, false_repairs):
    out = []
    n_pos = sum(d["contradiction"] for d in docs.values())
    combos = [(s["entity"], s["variant"], "in_call") for s in systems if s["kind"] == "llm"]
    combos += [(k, "zero_shot", "oracle") for k in raw if any(f"{d}|oracle|zero_shot" in raw[k] for d in oracle_items)]
    for ent, var, task in combos:
        rs = [r for r in rows if r["system"] == ent and r["variant"] == var and r["task"] == task]
        sc = [r for r in rs if r["scored_edit"]]
        base = n_pos if task == "in_call" else len(oracle_items)
        act = Counter(r["action"] for r in rs)
        ins = [r for r in rs if r["contra_plug"] == "Insert"]
        rep = [r for r in rs if r["contra_plug"] == "Replace"]
        kw = [r["key_word_recall"] for r in sc if r["key_word_recall"] is not None]
        out.append({
            "model": ent, "variant": var, "task": task, "eligible_docs": base, "repairs": len(rs),
            "repair_rate": len(rs) / base if base else float("nan"),
            "target_correct_rate": float(np.mean([r["target_correct"] for r in rs])) if rs else float("nan"),
            "edits": act["edit"], "deletes": act["delete"], "keeps": act["keep"],
            "insert_delete_rate": float(np.mean([r["action"] == "delete" for r in ins])) if ins else float("nan"),
            "replace_edit_rate": float(np.mean([r["action"] == "edit" for r in rep])) if rep else float("nan"),
            "scored_edits": len(sc),
            "exact_match_rate": float(np.mean([r["exact_match"] for r in sc])) if sc else float("nan"),
            "mean_char_similarity": float(np.mean([r["char_similarity"] for r in sc])) if sc else float("nan"),
            "mean_key_word_recall": float(np.mean(kw)) if kw else float("nan"),
            "mean_words_changed": float(np.mean([r["words_changed"] for r in sc])) if sc else float("nan"),
            "mean_words_changed_needed": float(np.mean([r["words_changed_needed"] for r in sc])) if sc else float("nan"),
            "median_over_edit_words": float(np.median([r["over_edit_words"] for r in sc])) if sc else float("nan"),
            "mean_length_change_words": float(np.mean([r["length_change_words"] for r in sc])) if sc else float("nan"),
            "repairs_on_clean_docs": false_repairs.get(f"{ent}|{var}", 0) if task == "in_call" else None,
        })
    return out


def example_markdown(rows, per_system=6, seed=0):
    rng = random.Random(seed)
    lines = ["# Repair examples", "",
             "Replace-type contradictions where the model targeted the edited sentence and rewrote it. "
             "*Edited* is the sentence in the test document, *Original* the unedited version recovered from a "
             "sibling document, *Model* the model's replacement. Full list: repair_examples.csv.", ""]
    keyf = lambda r: (r["system"], r["variant"], r["task"])
    for k in sorted({keyf(r) for r in rows}):
        rs = [r for r in rows if keyf(r) == k and r["scored_edit"]]
        if not rs:
            continue
        ent, var, task = k
        lines += [f"## {DISPLAY.get(ent, ent)} · {VARIANT_NAME.get(var, var)} · "
                  f"{'in-call repair' if task == 'in_call' else 'oracle repair'}", ""]
        picks, seen = [], set()

        def add(r, why):
            if r and r["doc_id"] not in seen:
                seen.add(r["doc_id"]); picks.append((r, why))
        ex = [r for r in rs if r["exact_match"]]
        ne = sorted([r for r in rs if not r["exact_match"]], key=lambda r: -r["char_similarity"])
        add(ex[0] if ex else None, "exact restoration")
        add(ne[0] if ne else None, "closest non-exact")
        add(max(rs, key=lambda r: r["over_edit_words"]), "largest over-edit")
        add(min(rs, key=lambda r: r["char_similarity"]), "least similar to original")
        rest = [r for r in rs if r["doc_id"] not in seen]
        for r in rng.sample(rest, min(len(rest), max(0, per_system - len(picks)))):
            add(r, "random")
        for r, why in picks:
            lines += [f"**{r['doc_id']}** ({r['doc_type']}, {r['contra_type']}): {why}; similarity "
                      f"{r['char_similarity']:.2f}, words changed {r['words_changed']} (needed "
                      f"{r['words_changed_needed']})", "",
                      f"> **Edited:** {r['edited_sentence']}  ",
                      f"> **Original:** {r['original_sentence']}  ",
                      f"> **Model:** {r['replacement']}", ""]
    wrong = [r for r in rows if not r["target_correct"]]
    if wrong:
        lines += ["## Wrong target (first 5)", ""]
        for r in wrong[:5]:
            lines += [f"**{r['doc_id']}** · {DISPLAY.get(r['system'], r['system'])} · {r['task']}: changed "
                      f"sentence {r['sentence_id']} ({r['action']}), edited sentence was {r['gold_sentence_ids']}", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------------------
# Figures
# --------------------------------------------------------------------------------------

def setup_mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.size": 9, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
        "ytick.color": INK, "axes.titlecolor": INK, "axes.titlesize": 10, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "figure.facecolor": "white", "axes.facecolor": "white",
        "hatch.linewidth": 1.2, "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight"})
    return plt


def style_axis(ax, xlim=(0, 1)):
    ax.set_xlim(*xlim)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", length=0)


def hbar_panels(plt, systems, panels, path, title, note=None, xlim=(0, 1)):
    """panels: list of (subtitle, key, values{name: v}, ci{name: [lo, hi]} or None, reference_line or None)"""
    n = len(systems)
    fig, axes = plt.subplots(1, len(panels), figsize=(3.3 * len(panels) + 2.2, 0.36 * n + 1.3), sharey=True)
    axes = np.atleast_1d(axes)
    y = np.arange(n)[::-1]
    for ax, (sub, _, vals, cis, ref) in zip(axes, panels):
        for yi, s in zip(y, systems):
            v = vals.get(s["name"])
            if v is None or not np.isfinite(v):
                ax.text(0.01, yi, "n/a", va="center", color=INK2, fontsize=8)
                continue
            ax.barh(yi, v, height=0.6, color=s["color"], hatch="////" if s.get("variant") == "few_shot" else None,
                    edgecolor="white", linewidth=0)
            end = v
            if cis and s["name"] in cis:
                lo, hi = cis[s["name"]]
                ax.plot([lo, hi], [yi, yi], color=INK2, linewidth=1)
                end = max(v, hi)
            ax.text(end + 0.015 * (xlim[1] - xlim[0]), yi, f"{v:.2f}", va="center", color=INK, fontsize=8)
        if ref is not None:
            ax.axvline(ref[0], color=INK2, linewidth=0.8)
            ax.text(ref[0], -0.75, f" {ref[1]} {ref[0]:.2f}", color=INK2, fontsize=7, va="top")
        ax.set_title(sub)
        style_axis(ax, xlim)
    for ax in axes:
        ax.set_ylim(-1.0, n - 0.4)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([s["label"] for s in systems])
    two_line = any("\n" in p[0] for p in panels)
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, fontweight="bold", color=INK, y=1.08 if two_line else 1.02)
    from matplotlib.patches import Patch
    handles = [Patch(facecolor="#9c9c9c", label="zero-shot / fine-tuned"),
               Patch(facecolor="#9c9c9c", hatch="////", edgecolor="white", label="few-shot")]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.01, -0.06), ncol=2, fontsize=8)
    if note:
        fig.text(0.01, -0.1, note, fontsize=7.5, color=INK2, ha="left", va="top", wrap=True)
    fig.savefig(path)
    plt.close(fig)


def heatmap(plt, systems, rows, field, metric, path, title):
    vals = sorted({r["value"] for r in rows if r["field"] == field})
    npos = {r["value"]: r["n_pos"] for r in rows if r["field"] == field}
    M = np.full((len(systems), len(vals)), np.nan)
    for i, s in enumerate(systems):
        for j, v in enumerate(vals):
            r = next((r for r in rows if r["system"] == s["name"] and r["field"] == field and r["value"] == v), None)
            if r and r[metric] is not None:
                M[i, j] = r[metric]
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("seq", SEQ_BLUE)
    fig, ax = plt.subplots(figsize=(1.0 * len(vals) + 3.2, 0.4 * len(systems) + 1.6))
    ax.imshow(M, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            if np.isfinite(M[i, j]):
                ax.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=8,
                        color="white" if M[i, j] > 0.55 else INK)
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels([f"{v}\n(n={npos[v]})" for v in vals], fontsize=7.5, rotation=0)
    ax.set_yticks(range(len(systems)))
    ax.set_yticklabels([s["label"] for s in systems])
    ax.tick_params(length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_xticks(np.arange(-0.5, len(vals)), minor=True)
    ax.set_yticks(np.arange(-0.5, len(systems)), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="minor", length=0)
    ax.set_title(title)
    fig.savefig(path)
    plt.close(fig)


def cost_scatter(plt, systems, summary, cost_rows, path):
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FuncFormatter
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    xs, handles = [], []
    for s in systems:
        if s["kind"] != "llm":
            continue
        c = next((r for r in cost_rows if r["system"] == s["name"]), None)
        if not c or not c["cost_per_doc_usd"]:
            continue
        x, yv = c["cost_per_doc_usd"], summary[s["name"]]["localize_top3"]
        xs.append(x)
        mk = "s" if s["variant"] == "few_shot" else "o"
        ax.scatter([x], [yv], s=70, color=s["color"], edgecolor="white", linewidth=2, zorder=3, marker=mk)
        handles.append(Line2D([], [], linestyle="none", marker=mk, markersize=8, markerfacecolor=s["color"],
                              markeredgecolor="white", label=s["label"]))
    for s in systems:
        if s["kind"] == "modernbert":
            yv = summary[s["name"]]["localize_top3"]
            ax.axhline(yv, color=s["color"], linewidth=2, zorder=2)
            handles.append(Line2D([], [], color=s["color"], linewidth=2, label=f"{s['label']} (local GPU, ~$0)"))
    if xs:
        ax.set_xscale("log")
        ax.set_xlim(min(xs) / 1.6, max(xs) * 1.6)
        lo, hi = min(xs) / 1.6, max(xs) * 1.6
        ax.set_xticks([t for t in (0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2) if lo <= t <= hi])
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:.2f}" if v >= 0.01 else f"${v:.3f}"))
        ax.xaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
    ax.set_xlabel("API cost per document (USD, log scale)")
    ax.set_ylabel("Localize top-3")
    ax.set_ylim(0, 1)
    ax.grid(color=GRID, linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(handles=handles, fontsize=7.5, loc="upper left", bbox_to_anchor=(1.01, 1.0))
    ax.set_title("Localize top-3 vs API cost (circle = zero-shot, square = few-shot)")
    fig.savefig(path)
    plt.close(fig)


def calibration(plt, systems, docs, path, bins=5):
    llm = [s for s in systems if s["kind"] == "llm"]
    if not llm:
        return {}
    variants = [v for v in ("zero_shot", "few_shot") if any(s["variant"] == v for s in llm)]
    fig, axes = plt.subplots(1, len(variants), figsize=(4.2 * len(variants), 3.8), sharey=True)
    axes = np.atleast_1d(axes)
    edges = np.linspace(0, 1, bins + 1)
    ece = {}
    for ax, v in zip(axes, variants):
        ax.plot([0, 1], [0, 1], color=AXIS, linewidth=1)
        for s in [s for s in llm if s["variant"] == v]:
            conf = np.array([s["preds"][d]["doc_score"] for d in docs if not s["preds"][d]["missing"]])
            y = np.array([docs[d]["contradiction"] for d in docs if not s["preds"][d]["missing"]], float)
            xs, ys, e = [], [], 0.0
            for lo, hi in zip(edges[:-1], edges[1:]):
                sel = (conf >= lo) & ((conf < hi) | (hi == 1))
                if sel.sum():
                    xs.append(conf[sel].mean()); ys.append(y[sel].mean())
                    e += sel.sum() / len(conf) * abs(conf[sel].mean() - y[sel].mean())
            ece[s["name"]] = float(e)
            ax.plot(xs, ys, color=s["color"], linewidth=2, marker="o", markersize=6,
                    markeredgecolor="white", markeredgewidth=1.5, label=f"{DISPLAY.get(s['entity'])} (ECE {e:.2f})")
        ax.set_title(f"Document confidence calibration · {VARIANT_NAME[v]}")
        ax.set_xlabel("stated confidence that the document contradicts itself")
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.grid(color=GRID, linewidth=0.8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.legend(fontsize=7.5, loc="upper left")
    axes[0].set_ylabel("share of documents that contradict themselves")
    fig.savefig(path)
    plt.close(fig)
    return ece


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------

def write_csv(path, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


def fmt(v, ci=None):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "–"
    return f"{v:.3f}" + (f" [{ci[0]:.2f}, {ci[1]:.2f}]" if ci else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--items", default="benchmark/test_items.jsonl")
    ap.add_argument("--results", default="results")
    ap.add_argument("--modernbert", action="append", default=[], metavar="NAME=PREDICTIONS.jsonl")
    ap.add_argument("--reference", default=None, help="system for paired comparisons (default: first --modernbert)")
    ap.add_argument("--out_dir", default="comparison")
    ap.add_argument("--bootstrap", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    if not args.modernbert and Path("runs/base_full_3/eval_test/predictions.jsonl").exists():
        args.modernbert = ["base_full_3=runs/base_full_3/eval_test/predictions.jsonl"]

    docs, oracle_items = load_docs(args.items)
    systems = [modernbert_system(*spec.split("=", 1), docs) for spec in args.modernbert]
    llm, raw = llm_systems(args.results, docs) if Path(args.results).exists() else ([], {})
    systems += llm
    if not systems:
        raise SystemExit("no systems to compare: pass --modernbert and/or --results")
    # A reduced run (e.g. --limit) covers only some documents. Score every system on the
    # documents that every LLM system attempted, so comparisons stay paired; documents that
    # were attempted but failed still count as failures.
    attempted = [s["attempted"] for s in systems if s["kind"] == "llm"]
    if attempted:
        common = set.intersection(*attempted)
        if len(common) < len(docs):
            print(f"note: LLM results cover {len(common)} of {len(docs)} test documents; "
                  f"scoring all systems on those {len(common)} (paired).")
            docs = {k: v for k, v in docs.items() if k in common}
            oracle_items = {k: v for k, v in oracle_items.items() if k in common}
    used = set()
    for s in systems:
        s["color"] = entity_color(s["entity"], used)
    ref = args.reference or (systems[0]["name"] if systems[0]["kind"] == "modernbert" else None)
    if any(s.get("mock") for s in systems):
        print("WARNING: results contain MOCK (simulated) answers; these numbers are not real.")

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    ids = sorted(docs)
    caches = {s["name"]: per_doc_cache(s, docs) for s in systems}
    summary = {}
    for s in systems:
        m = metrics_from_cache(caches[s["name"]], ids)
        m.update(plug_metrics(caches[s["name"]], docs, ids))
        m["n_failed"] = sum(s["preds"][d]["missing"] for d in docs) if s["kind"] == "llm" else 0
        summary[s["name"]] = m
    print(f"bootstrapping ({args.bootstrap} resamples x {len(systems)} systems) ...", flush=True)
    ci, paired = bootstrap_all(systems, caches, docs, ref, args.bootstrap, args.seed)

    pos = [d for d in docs.values() if d["contradiction"]]
    chance = {"top1": np.mean([chance_topk(d["n_sentences"], len(d["evidence_ids"]), 1) for d in pos]),
              "top3": np.mean([chance_topk(d["n_sentences"], len(d["evidence_ids"]), 3) for d in pos])}
    for plug in ("Insert", "Replace"):
        pp = [d for d in pos if d["contra_plug"] == plug]
        chance[f"{plug.lower()}_top3"] = np.mean([chance_topk(d["n_sentences"], len(d["evidence_ids"]), 3) for d in pp]) if pp else float("nan")

    bd_rows = [r for s in systems for r in breakdowns(s, caches[s["name"]], docs)]
    rep_rows, false_repairs = repair_rows(systems, raw, docs, oracle_items)
    rep_sum = repair_summary(rep_rows, systems, docs, oracle_items, raw, false_repairs)

    cost_rows = []
    for key, recs in raw.items():
        for task, var in (("main", "zero_shot"), ("main", "few_shot"), ("oracle", "zero_shot")):
            rs = [r for r in recs.values() if r["task"] == task and r["variant"] == var]
            if not rs:
                continue
            ok = [r for r in rs if r.get("status") == "ok"]
            cost = sum(r.get("cost_usd") or 0 for r in rs)
            cost_rows.append({"system": f"{key}|{var}" if task == "main" else f"{key}|oracle", "model": key,
                              "task": task, "variant": var, "requests": len(rs), "ok": len(ok),
                              "parse_errors": sum(r.get("status") == "parse_error" for r in rs),
                              "api_errors": sum(r.get("status") == "api_error" for r in rs),
                              "total_cost_usd": round(cost, 4), "cost_per_doc_usd": round(cost / max(1, len(rs)), 5),
                              "mean_latency_s": round(float(np.mean([r["latency_s"] for r in ok if r.get("latency_s")] or [0])), 2),
                              "mean_output_tokens": round(float(np.mean([(r.get("usage") or {}).get("completion_tokens") or 0 for r in ok] or [0]))),
                              "models_returned": ";".join(sorted({str(r.get("model_returned")) for r in ok}))})

    # ---------------- tables ----------------
    sum_rows = []
    for s in systems:
        m, c = summary[s["name"]], ci.get(s["name"], {})
        row = {"system": s["name"], "label": s["label"], "kind": s["kind"], **{k: m.get(k) for k in [
            "localize_top1", "localize_top3", "top1_any_contradiction", "insert_top3", "replace_top3",
            "detect_auroc", "detect_auroc_wiki_story", "detect_auroc_excl_sibling_neg",
            "detect_auroc_wiki_story_excl_sibling_neg", "detect_f1", "false_alarm_rate", "false_alarm_rate_clean_neg",
            "flag_rate_sibling_neg", "sent_ap", "sent_f1",
            "all_found_rate", "n_failed"]}}
        for k in ("localize_top1", "localize_top3", "detect_auroc", "detect_auroc_wiki_story", "replace_top3"):
            if k in c:
                row[f"{k}_ci_lo"], row[f"{k}_ci_hi"] = c[k]
        if s["name"] in paired:
            for k in ("localize_top3", "detect_auroc_wiki_story", "replace_top3"):
                if k in paired[s["name"]]:
                    row[f"{k}_diff_vs_ref"] = paired[s["name"]][k]["mean_diff"]
                    row[f"{k}_p_better_than_ref"] = paired[s["name"]][k]["p_better"]
        sum_rows.append(row)
    write_csv(out / "summary.csv", sum_rows)
    write_csv(out / "breakdowns.csv", bd_rows)
    write_csv(out / "repair_summary.csv", rep_sum)
    write_csv(out / "repair_examples.csv", [{k: (json.dumps(v) if isinstance(v, list) else v) for k, v in r.items()}
                                            for r in rep_rows])
    write_csv(out / "cost.csv", cost_rows)
    audit = []
    for did, d in sorted(docs.items()):
        if not is_sibling_neg(d):
            continue
        row = {"doc_id": did, "doc_type": d["doc_type"], "hand_label": ""}
        for s in systems:
            p = s["preds"][did]
            top = int(np.argmax(p["sent_score"])) + 1 if p["sent_score"].any() else None
            row[f"{s['name']} verdict"] = "YES" if p["doc_pred"] else "NO"
            row[f"{s['name']} top sentence"] = f"S{top}: {d['sentences'][top - 1]}" if top else ""
        audit.append(row)
    write_csv(out / "sibling_negatives.csv", audit)
    (out / "repair_examples.md").write_text(example_markdown(rep_rows), encoding="utf-8")

    md = ["# ContraDoc test split: frontier LLMs vs ModernBERT", "",
          f"{len(docs)} documents ({len(pos)} contradictory, {len(docs) - len(pos)} clean). Brackets: 95% bootstrap CI "
          f"over documents ({args.bootstrap} resamples). Chance: top-1 {chance['top1']:.3f}, top-3 {chance['top3']:.3f}, "
          f"Replace top-3 {chance['replace_top3']:.3f}. News Detect is confounded by article era; use the wiki+story column.", "",
          "Sibling negatives: clean-labelled documents with numeric IDs; several carry real GPT-made contradictions, so "
          "the cleanest Detect column excludes them and their verdicts are listed in sibling_negatives.csv for hand audit.", "",
          "| System | Top-1 | Top-3 | Replace top-3 | Detect AUROC (wiki+story, excl. sibling neg) | Detect AUROC (wiki+story) | Detect AUROC (all) | False alarms (clean neg) | Flagged sibling neg | Sentence AP | Failed |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in systems:
        m, c = summary[s["name"]], ci.get(s["name"], {})
        md.append(f"| {s['label']} | {fmt(m.get('localize_top1'), c.get('localize_top1'))} | "
                  f"{fmt(m.get('localize_top3'), c.get('localize_top3'))} | {fmt(m.get('replace_top3'), c.get('replace_top3'))} | "
                  f"{fmt(m.get('detect_auroc_wiki_story_excl_sibling_neg'), c.get('detect_auroc_wiki_story_excl_sibling_neg'))} | "
                  f"{fmt(m.get('detect_auroc_wiki_story'), c.get('detect_auroc_wiki_story'))} | {fmt(m.get('detect_auroc'))} | "
                  f"{fmt(m.get('false_alarm_rate_clean_neg'))} | {fmt(m.get('flag_rate_sibling_neg'))} | "
                  f"{fmt(m.get('sent_ap'))} | {m.get('n_failed', 0)} |")
    if paired:
        md += ["", f"## Paired comparison against {DISPLAY.get(ref, ref)}", "",
               "Difference (system minus reference) on the same resampled documents; P = share of resamples where the system is better.", "",
               "| System | Top-3 diff | P | Replace top-3 diff | P | Detect AUROC wiki+story diff | P |", "|---|---|---|---|---|---|---|"]
        for s in systems:
            pr = paired.get(s["name"])
            if not pr:
                continue
            cell = lambda k: (f"{pr[k]['mean_diff']:+.3f} [{pr[k]['ci'][0]:+.2f}, {pr[k]['ci'][1]:+.2f}] | {pr[k]['p_better']:.2f}"
                              if k in pr else "– | –")
            md.append(f"| {s['label']} | {cell('localize_top3')} | {cell('replace_top3')} | {cell('detect_auroc_wiki_story')} |")
    if rep_sum:
        md += ["", "## Repair", "",
               "| Model | Task | Repairs | Right sentence | Insert→delete | Replace→edit | Scored edits | Exact | Similarity | Key-word recall | Words changed (needed) | Repairs on clean docs |",
               "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in rep_sum:
            md.append(f"| {DISPLAY.get(r['model'], r['model'])} · {VARIANT_NAME[r['variant']]} | {r['task']} | "
                      f"{r['repairs']}/{r['eligible_docs']} | {fmt(r['target_correct_rate'])} | {fmt(r['insert_delete_rate'])} | "
                      f"{fmt(r['replace_edit_rate'])} | {r['scored_edits']} | {fmt(r['exact_match_rate'])} | "
                      f"{fmt(r['mean_char_similarity'])} | {fmt(r['mean_key_word_recall'])} | "
                      f"{fmt(r['mean_words_changed'])} ({fmt(r['mean_words_changed_needed'])}) | "
                      f"{r['repairs_on_clean_docs'] if r['repairs_on_clean_docs'] is not None else '–'} |")
    if cost_rows:
        md += ["", "## Cost and reliability", "", "| Model | Task | Requests | OK | Parse errors | API errors | Cost (USD) | Per doc | Latency (s) | Model version |",
               "|---|---|---|---|---|---|---|---|---|---|"]
        for r in cost_rows:
            md.append(f"| {DISPLAY.get(r['model'], r['model'])} | {r['task']} {VARIANT_NAME[r['variant']]} | {r['requests']} | {r['ok']} | "
                      f"{r['parse_errors']} | {r['api_errors']} | {r['total_cost_usd']:.2f} | {r['cost_per_doc_usd']:.3f} | "
                      f"{r['mean_latency_s']} | {r['models_returned']} |")
    if any(s.get("mock") for s in systems):
        md.insert(1, "\n> **WARNING: MOCK RESULTS (simulated answers) — not real model outputs.**\n")

    # ---------------- figures ----------------
    plt = setup_mpl()
    note = "Bars: point estimate; whiskers: 95% bootstrap CI over documents. Hatched: few-shot prompt."
    hbar_panels(plt, systems, [
        ("Top-1: edited sentence ranked first", "localize_top1", {k: v.get("localize_top1") for k, v in summary.items()},
         {k: v["localize_top1"] for k, v in ci.items() if "localize_top1" in v}, (chance["top1"], "chance")),
        ("Top-3: edited sentence in top three", "localize_top3", {k: v.get("localize_top3") for k, v in summary.items()},
         {k: v["localize_top3"] for k, v in ci.items() if "localize_top3" in v}, (chance["top3"], "chance"))],
        out / "fig_localize.png", "Localize: finding the sentence that creates the contradiction", note)
    hbar_panels(plt, systems, [
        ("Detect AUROC, wiki + story,\nexcl. sibling negatives", "x", {k: v.get("detect_auroc_wiki_story_excl_sibling_neg") for k, v in summary.items()},
         {k: v["detect_auroc_wiki_story_excl_sibling_neg"] for k, v in ci.items() if "detect_auroc_wiki_story_excl_sibling_neg" in v}, (0.5, "chance")),
        ("Detect AUROC, wiki + story", "detect_auroc_wiki_story", {k: v.get("detect_auroc_wiki_story") for k, v in summary.items()},
         {k: v["detect_auroc_wiki_story"] for k, v in ci.items() if "detect_auroc_wiki_story" in v}, (0.5, "chance")),
        ("Detect AUROC, all documents", "detect_auroc", {k: v.get("detect_auroc") for k, v in summary.items()},
         {k: v["detect_auroc"] for k, v in ci.items() if "detect_auroc" in v}, (0.5, "chance"))],
        out / "fig_detect.png", "Detect: does the document contradict itself?",
        note + " News documents are confounded by article era, so wiki + story is the fair comparison; "
        "sibling negatives (clean-labelled docs that may contain GPT edits) are excluded in the left panel.")
    hbar_panels(plt, systems, [
        ("Insert edits: top-3", "insert_top3", {k: v.get("insert_top3") for k, v in summary.items()},
         {k: v["insert_top3"] for k, v in ci.items() if "insert_top3" in v}, (chance["insert_top3"], "chance")),
        ("Replace edits: top-3", "replace_top3", {k: v.get("replace_top3") for k, v in summary.items()},
         {k: v["replace_top3"] for k, v in ci.items() if "replace_top3" in v}, (chance["replace_top3"], "chance"))],
        out / "fig_insert_replace.png", "Inserted vs replaced sentences", note)
    heatmap(plt, systems, bd_rows, "contra_type", "localize_top3", out / "fig_contra_type.png",
            "Localize top-3 by contradiction type")
    llm_sys = [s for s in systems if s["kind"] == "llm"]
    for task, fname, title in (("in_call", "fig_repair_incall.png", "Repair after the model's own YES answer"),
                               ("oracle", "fig_repair_oracle.png", "Repair when told which sentence is wrong (Replace docs)")):
        rs = [r for r in rep_sum if r["task"] == task]
        if not rs:
            continue
        rsys = []
        for r in rs:
            base = next((s for s in llm_sys if s["entity"] == r["model"]), None)
            rsys.append({"name": f"{r['model']}|{r['variant']}", "label": f"{DISPLAY.get(r['model'], r['model'])} · {VARIANT_NAME[r['variant']]}",
                         "color": base["color"] if base else PALETTE[7], "variant": r["variant"]})
        val = lambda k: {f"{r['model']}|{r['variant']}": r[k] for r in rs}
        hbar_panels(plt, rsys, [("Right sentence changed", "t", val("target_correct_rate"), None, None),
                                ("Exact restoration (Replace)", "e", val("exact_match_rate"), None, None),
                                ("Similarity to original", "s", val("mean_char_similarity"), None, None),
                                ("Key-word recall", "k", val("mean_key_word_recall"), None, None)],
                    out / fname, title, "Scored edits: Replace documents where the model rewrote the edited sentence "
                    "and the original was recovered from a sibling document.")
    if cost_rows and llm_sys:
        cost_scatter(plt, systems, summary, cost_rows, out / "fig_cost_vs_top3.png")
    ece = calibration(plt, systems, docs, out / "fig_calibration.png")

    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    json.dump({"summary": summary, "bootstrap_95ci": ci, "paired_vs_reference": paired, "reference": ref,
               "chance": chance, "repair_summary": rep_sum, "calibration_ece": ece, "cost": cost_rows},
              open(out / "metrics.json", "w"), indent=2, default=float)
    print("\n".join(md[:len(systems) + 6]))
    print(f"\nWrote {out}/: summary.md, summary.csv, breakdowns.csv, repair_summary.csv, repair_examples.md/.csv, "
          f"cost.csv, metrics.json and figures fig_*.png")


if __name__ == "__main__":
    main()