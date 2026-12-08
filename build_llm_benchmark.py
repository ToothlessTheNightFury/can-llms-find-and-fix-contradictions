#!/usr/bin/env python3
"""
build_llm_benchmark.py -- build the frontier-LLM benchmark from the cleaned ContraDoc split.

Writes <out_dir>/<split>_items.jsonl: one request per line, ready for run_llm_benchmark.py.

Tasks
  main    Every document (contradictory and clean). The model decides whether the document
          contradicts itself (with a confidence), ranks up to 5 sentences involved (with
          confidences) and, if it answers YES, repairs one sentence (edit or delete).
          Two variants: zero_shot and few_shot (one contradictory + one clean example taken
          from the TRAIN split only).
  oracle  Replace-type contradictory documents only. The model is told which sentence creates
          the contradiction and asked only to repair it (proposal's repair protocol), so
          repair quality is measured separately from localisation.

Documents are shown as numbered sentences ([S1] ...), using the same sentence split as
ModernBERT, so answers map exactly onto sentence IDs.

Repair answer key (stored with each item, never sent to the model)
  Insert  -> the inserted sentence had no original: correct action is "delete".
  Replace -> the original sentence, recovered from a sibling version of the same base
             document when one exists; otherwise null (hand audit).

Usage
  python build_llm_benchmark.py --data_dir data_clean_v2 --split test
  python build_llm_benchmark.py --data_dir data_clean_v2 --split val     # for prompt tuning
"""
import argparse
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

PROMPT_VERSION = "v1"

SYSTEM_PROMPT = "You are a meticulous reader who checks documents for internal consistency."

MAIN_INSTRUCTIONS = """Below is a document split into numbered sentences.

Task: decide whether the document contradicts itself. A self-contradiction is two statements in the same document that cannot both be true, for example different dates, numbers, outcomes, attitudes, causes or relationships for the same thing, or a single sentence that contradicts itself. Judge only the document's internal consistency, not whether it agrees with the outside world or your own knowledge. Many documents contain no contradiction.

Answer with a JSON object with these fields:
- "explanation": one or two sentences on your reasoning.
- "contradiction": "YES" if the document contradicts itself, otherwise "NO".
- "confidence": your probability, from 0 to 1, that the document contains a self-contradiction.
- "sentences": up to 5 sentences most likely to be involved in a contradiction, most likely first, each as {"id": <sentence number>, "confidence": <probability from 0 to 1 that this sentence is part of a contradiction>}. Include every sentence that takes part in the contradiction (both sides). If you answer "NO", list any sentences you found suspicious with low confidence, or leave the list empty.
- "repair": if you answer "YES", remove the contradiction by changing one sentence, the one most likely to have been altered to create it: {"sentence_id": <number>, "action": "edit" or "delete", "replacement": <the full corrected sentence for "edit", otherwise null>}. Make the smallest change that removes the contradiction. If you answer "NO", use {"sentence_id": null, "action": "none", "replacement": null}.

Return only the JSON object."""

ORACLE_INSTRUCTIONS = """Below is a document split into numbered sentences. The document contradicts itself: {flag_text} has been identified as creating a contradiction with the rest of the document.

Task: repair the document so that it no longer contradicts itself.

Answer with a JSON object with these fields:
- "explanation": one sentence describing the contradiction.
- "sentence_id": the number of the sentence you change. Usually this is the identified sentence, but you may choose a different sentence if changing it is the better fix.
- "action": "edit" (rewrite the sentence), "delete" (remove it) or "keep" (no change is needed).
- "replacement": for "edit", the full rewritten sentence; otherwise null.

Make the smallest change that removes the contradiction. Return only the JSON object."""

MAIN_SCHEMA = {
    "name": "contradiction_report",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["explanation", "contradiction", "confidence", "sentences", "repair"],
        "properties": {
            "explanation": {"type": "string"},
            "contradiction": {"type": "string", "enum": ["YES", "NO"]},
            "confidence": {"type": "number"},
            "sentences": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["id", "confidence"],
                    "properties": {"id": {"type": "integer"}, "confidence": {"type": "number"}},
                },
            },
            "repair": {
                "type": "object",
                "additionalProperties": False,
                "required": ["sentence_id", "action", "replacement"],
                "properties": {
                    "sentence_id": {"type": ["integer", "null"]},
                    "action": {"type": "string", "enum": ["edit", "delete", "none"]},
                    "replacement": {"type": ["string", "null"]},
                },
            },
        },
    },
}

ORACLE_SCHEMA = {
    "name": "repair_report",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["explanation", "sentence_id", "action", "replacement"],
        "properties": {
            "explanation": {"type": "string"},
            "sentence_id": {"type": "integer"},
            "action": {"type": "string", "enum": ["edit", "delete", "keep"]},
            "replacement": {"type": ["string", "null"]},
        },
    },
}


# --------------------------------------------------------------------------------------

def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def key(s):
    return re.sub(r"\W+", "", s.casefold())


def numbered(doc):
    return "\n".join(f"[S{i + 1}] {s['text']}" for i, s in enumerate(doc["sentences"]))


def recover_original(doc, siblings, min_ratio=0.6):
    """For a Replace edit, find the unedited sentence in a sibling version of the same base
    document: the most similar sibling sentence that does not also appear in this document."""
    ev = [s["text"] for s in doc["sentences"] if s["is_evidence"]]
    if not ev:
        return None, None, 0.0
    ev_text = " ".join(ev)
    ev_key = key(ev_text)
    own = {key(s["text"]) for s in doc["sentences"]}
    best = (0.0, None, None)
    for o in siblings:
        okeys = {key(s["text"]) for s in o["sentences"]}
        if ev_key in okeys:                     # sibling carries the same edit
            continue
        for s in o["sentences"]:
            k = key(s["text"])
            if k in own:
                continue
            r = SequenceMatcher(None, ev_key, k, autojunk=False).ratio()
            if r > best[0]:
                best = (r, s["text"], o["id"])
    if best[0] >= min_ratio:
        return best[1], best[2], round(best[0], 3)
    return None, None, round(best[0], 3)


def repair_key(doc, siblings):
    if doc["source"] != "pos":
        return None
    ev_ids = [i + 1 for i, s in enumerate(doc["sentences"]) if s["is_evidence"]]
    edited = " ".join(doc["sentences"][i - 1]["text"] for i in ev_ids)
    if doc.get("contra_plug") == "Insert":
        return {"gold_action": "delete", "edited_sentence_ids": ev_ids, "edited_text": edited,
                "original_text": None, "original_source": None, "match_ratio": None}
    orig, src, ratio = recover_original(doc, siblings)
    return {"gold_action": "edit", "edited_sentence_ids": ev_ids, "edited_text": edited,
            "original_text": orig, "original_source": src, "match_ratio": ratio}


def gold_of(doc, siblings):
    return {
        "source": doc["source"],
        "contradiction": doc["source"] == "pos",
        "n_sentences": len(doc["sentences"]),
        "contradiction_ids": [i + 1 for i, s in enumerate(doc["sentences"]) if s["label"]],
        "evidence_ids": [i + 1 for i, s in enumerate(doc["sentences"]) if s["is_evidence"]],
        "ref_ids": [i + 1 for i, s in enumerate(doc["sentences"]) if s["is_ref"] and not s["is_evidence"]],
        "labels_complete": doc["labels_complete"],
        "doc_type": doc["doc_type"], "contra_plug": doc.get("contra_plug"),
        "contra_type": doc.get("contra_type") or [], "scope": doc.get("scope") or [],
        "repair": repair_key(doc, siblings),
    }


def example_answer(doc, rk):
    """Gold answer for a few-shot example (built only from TRAIN documents)."""
    if doc["source"] == "neg":
        return {"explanation": "Every statement in the document is consistent with the others.",
                "contradiction": "NO", "confidence": 0.05, "sentences": [],
                "repair": {"sentence_id": None, "action": "none", "replacement": None}}
    ev = [i + 1 for i, s in enumerate(doc["sentences"]) if s["is_evidence"]]
    refs = [i + 1 for i, s in enumerate(doc["sentences"]) if s["is_ref"] and not s["is_evidence"]]
    sents = [{"id": i, "confidence": 0.9} for i in ev] + [{"id": i, "confidence": 0.8} for i in refs]
    pair = ", ".join(f"[S{i}]" for i in refs) or "another sentence"
    return {"explanation": f"[S{ev[0]}] makes a claim that cannot be true at the same time as {pair}.",
            "contradiction": "YES", "confidence": 0.9, "sentences": sents[:5],
            "repair": {"sentence_id": ev[0], "action": "edit", "replacement": rk["original_text"]}}


def pick_examples(train_docs, groups, seed, max_chars):
    rng = random.Random(seed)
    pos = []
    for d in train_docs:
        if (d["source"] == "pos" and d["labels_complete"] and d.get("contra_plug") == "Replace"
                and len(d["text"]) <= max_chars
                and sum(s["is_evidence"] for s in d["sentences"]) == 1
                and any(s["is_ref"] and not s["is_evidence"] for s in d["sentences"])):
            rk = repair_key(d, [o for o in groups[d["group_id"]] if o["id"] != d["id"]])
            if rk["original_text"]:
                pos.append((d, rk))
    neg = [d for d in train_docs if d["source"] == "neg" and len(d["text"]) <= max_chars]
    if not pos or not neg:
        raise SystemExit("could not find few-shot examples in train; raise --example_max_chars")
    p, rk = rng.choice(sorted(pos, key=lambda x: x[0]["id"]))
    n = rng.choice(sorted(neg, key=lambda x: x["id"]))
    return [(p, rk), (n, None)]


def main_messages(doc, examples):
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for ex, rk in examples:
        msgs.append({"role": "user", "content": f"{MAIN_INSTRUCTIONS}\n\nDocument:\n{numbered(ex)}"})
        msgs.append({"role": "assistant", "content": json.dumps(example_answer(ex, rk), ensure_ascii=False)})
    msgs.append({"role": "user", "content": f"{MAIN_INSTRUCTIONS}\n\nDocument:\n{numbered(doc)}"})
    return msgs


def oracle_messages(doc, flagged):
    flag_text = (f"sentence [S{flagged[0]}]" if len(flagged) == 1
                 else "sentences " + ", ".join(f"[S{i}]" for i in flagged))
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": ORACLE_INSTRUCTIONS.format(flag_text=flag_text)
             + f"\n\nDocument:\n{numbered(doc)}"}]


def prompt_hash(messages, schema):
    return hashlib.sha1(json.dumps([messages, schema], sort_keys=True).encode()).hexdigest()[:12]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data_dir", default="data_clean_v2")
    ap.add_argument("--split", default="test", choices=["test", "val"])
    ap.add_argument("--out_dir", default="benchmark")
    ap.add_argument("--seed", type=int, default=7, help="few-shot example choice")
    ap.add_argument("--example_max_chars", type=int, default=2500, help="keep few-shot examples short")
    ap.add_argument("--oracle_scope", default="replace", choices=["replace", "all"],
                    help="oracle repair on Replace documents only (default) or all contradictory documents")
    args = ap.parse_args()

    data = Path(args.data_dir)
    report = json.load(open(data / "cleaning_report.json")) if (data / "cleaning_report.json").exists() else {}
    if report.get("cleaning_version", 1) < 2:
        raise SystemExit(f"{data} is not cleaning v2 data; run clean_contradoc.py first.")
    train = load_jsonl(data / "train.jsonl")
    docs = load_jsonl(data / f"{args.split}.jsonl")

    groups = defaultdict(list)
    for d in train + docs:
        groups[d["group_id"]].append(d)

    examples = pick_examples(train, groups, args.seed, args.example_max_chars)
    items = []
    for d in docs:
        sibs = [o for o in groups[d["group_id"]] if o["id"] != d["id"]]
        gold = gold_of(d, sibs)
        for variant, exs in (("zero_shot", []), ("few_shot", examples)):
            msgs = main_messages(d, exs)
            items.append({"item_id": f"{d['id']}|main|{variant}", "doc_id": d["id"], "split": args.split,
                          "task": "main", "variant": variant, "prompt_version": PROMPT_VERSION,
                          "messages": msgs, "response_format": MAIN_SCHEMA,
                          "prompt_hash": prompt_hash(msgs, MAIN_SCHEMA),
                          "sentences": [s["text"] for s in d["sentences"]], "gold": gold})
        if d["source"] == "pos" and (args.oracle_scope == "all" or d.get("contra_plug") == "Replace"):
            msgs = oracle_messages(d, gold["evidence_ids"])
            items.append({"item_id": f"{d['id']}|oracle|zero_shot", "doc_id": d["id"], "split": args.split,
                          "task": "oracle", "variant": "zero_shot", "prompt_version": PROMPT_VERSION,
                          "messages": msgs, "response_format": ORACLE_SCHEMA,
                          "prompt_hash": prompt_hash(msgs, ORACLE_SCHEMA),
                          "sentences": [s["text"] for s in d["sentences"]], "gold": gold})

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{args.split}_items.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")

    pos = [d for d in docs if d["source"] == "pos"]
    rk = [gold_of(d, [o for o in groups[d["group_id"]] if o["id"] != d["id"]])["repair"] for d in pos]
    chars = Counter()
    for it in items:
        chars[(it["task"], it["variant"])] += sum(len(m["content"]) for m in it["messages"])
    manifest = {
        "split": args.split, "prompt_version": PROMPT_VERSION, "data_dir": str(data.resolve()),
        "documents": len(docs), "contradictory": len(pos), "clean": len(docs) - len(pos),
        "items": dict(Counter(f"{it['task']}|{it['variant']}" for it in items)),
        "repair_keys": {
            "insert_delete": sum(r["gold_action"] == "delete" for r in rk),
            "replace_with_original": sum(r["gold_action"] == "edit" and bool(r["original_text"]) for r in rk),
            "replace_needs_hand_audit": sum(r["gold_action"] == "edit" and not r["original_text"] for r in rk),
        },
        "few_shot_examples": [ex["id"] for ex, _ in examples],
        "approx_input_tokens_per_item": {f"{t}|{v}": round(c / 3.6 / max(1, sum(
            1 for it in items if it["task"] == t and it["variant"] == v))) for (t, v), c in chars.items()},
    }
    json.dump(manifest, open(out / f"{args.split}_manifest.json", "w"), indent=2)
    print(json.dumps(manifest, indent=2))
    print(f"\nWrote {out / (args.split + '_items.jsonl')} ({len(items)} requests per model)")


if __name__ == "__main__":
    main()