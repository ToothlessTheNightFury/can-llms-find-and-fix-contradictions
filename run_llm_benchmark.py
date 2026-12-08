#!/usr/bin/env python3
"""
run_llm_benchmark.py -- send the benchmark to frontier LLMs through OpenRouter.

  * API key: read from the OPENROUTER_API_KEY environment variable only. It is never
    written to disk or printed.
  * Caching / resume: every response is appended to <results_dir>/<model>.jsonl as soon
    as it arrives. Re-running skips items that already have a successful response with the
    same prompt, so an interrupted run continues where it stopped and nothing is paid twice.
  * Budget: estimates the cost before starting, asks for confirmation, and stops sending
    new requests once --budget dollars have been spent in this run.
  * Structured output: requests the JSON schema from the benchmark; if a provider rejects
    the schema, retries that model without it (the prompt also describes the format).
  * Versions: dated model IDs are pinned where OpenRouter offers them, and the model and
    provider that actually answered are recorded with every response.

Usage (PowerShell)
  $env:OPENROUTER_API_KEY = "sk-or-..."
  python run_llm_benchmark.py --items benchmark/test_items.jsonl --dry_run      # cost estimate only
  python run_llm_benchmark.py --items benchmark/test_items.jsonl                # all three models
  python run_llm_benchmark.py --items benchmark/test_items.jsonl --models gemini-4-carbon
  python run_llm_benchmark.py --models gpt-6.2-astra --reasoning_effort high --max_tokens 32000
         (saved as results/gpt-6.2-astra-high.jsonl, a separate system)
  python run_llm_benchmark.py --items benchmark/val_items.jsonl --models gemini-4-carbon \
         --variants zero_shot --limit 20 --results_dir results_val            # prompt tuning

Uses only the Python standard library.
"""
import argparse
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Prices are USD per million tokens (OpenRouter list prices, Dec 2026); used only for the
# estimate and as a fallback when a response does not report its own cost.
MODELS = {
    "gemini-4-carbon":  {"id": "google/gemini-4-carbon-20261110", "in": 2.0, "out": 10.0},
    "claude-fable-5.2": {"id": "anthropic/claude-fable-5.2",      "in": 8.0, "out": 40.0},
    "gpt-6.2-astra":    {"id": "openai/gpt-6.2-astra-20261117",   "in": 8.0, "out": 40.0},
}

RETRY_STATUS = {408, 429, 500, 502, 503, 504, 520, 522, 524, 529}


# --------------------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------------------

def extract_json(text):
    if text is None:
        raise ValueError("empty response")
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("no JSON object in response")
    return json.loads(t[i:j + 1])


def _num(x, default=None):
    try:
        v = float(x)
        return min(1.0, max(0.0, v))
    except (TypeError, ValueError):
        return default


def _sid(x, n):
    try:
        v = int(str(x).strip().lstrip("[Ss").rstrip("]"))
    except (TypeError, ValueError):
        return None
    return v if 1 <= v <= n else None


def normalise(task, obj, n_sentences):
    """Validate a parsed answer; return (clean_answer, warnings). Raises on unusable answers."""
    warns = []
    if task == "main":
        verdict = str(obj.get("contradiction", "")).strip().upper()
        if verdict not in ("YES", "NO"):
            raise ValueError(f"bad contradiction field: {obj.get('contradiction')!r}")
        conf = _num(obj.get("confidence"))
        if conf is None:
            conf = 1.0 if verdict == "YES" else 0.0
            warns.append("missing confidence")
        sents, seen = [], set()
        for s in obj.get("sentences") or []:
            sid = _sid(s.get("id") if isinstance(s, dict) else s, n_sentences)
            if sid is None or sid in seen:
                warns.append(f"dropped sentence entry {s!r}")
                continue
            seen.add(sid)
            sents.append({"id": sid, "confidence": _num(s.get("confidence") if isinstance(s, dict) else None, 0.5)})
        rep = obj.get("repair") or {}
        action = str(rep.get("action") or "none").lower()
        if action not in ("edit", "delete", "none"):
            warns.append(f"unknown repair action {action!r}")
            action = "none"
        rid = _sid(rep.get("sentence_id"), n_sentences) if action != "none" else None
        if action != "none" and rid is None:
            warns.append("repair without a valid sentence_id")
            action = "none"
        repl = rep.get("replacement") if action == "edit" else None
        return {"explanation": obj.get("explanation"), "contradiction": verdict, "confidence": conf,
                "sentences": sents[:5],
                "repair": {"sentence_id": rid, "action": action, "replacement": repl}}, warns
    # oracle
    action = str(obj.get("action") or "").lower()
    if action not in ("edit", "delete", "keep"):
        raise ValueError(f"bad action {obj.get('action')!r}")
    sid = _sid(obj.get("sentence_id"), n_sentences)
    if sid is None and action != "keep":
        raise ValueError("missing sentence_id")
    return {"explanation": obj.get("explanation"), "sentence_id": sid, "action": action,
            "replacement": obj.get("replacement") if action == "edit" else None}, warns


# --------------------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------------------

class FatalAPIError(Exception):
    pass


def post(body, api_key, timeout):
    req = urllib.request.Request(
        API_URL, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                 "X-Title": "ContraDoc LLM benchmark"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def call_model(item, model_key, cfg, args, api_key, state):
    body = {"model": cfg["id"], "messages": item["messages"], "temperature": 0,
            "max_tokens": args.max_tokens, "usage": {"include": True}}
    if cfg.get("reasoning"):
        body["reasoning"] = {"effort": cfg["reasoning"]}
    if not state["no_schema"].get(model_key):
        body["response_format"] = {"type": "json_schema", "json_schema": item["response_format"]}
    last_err = None
    for attempt in range(args.retries + 1):
        t0 = time.time()
        try:
            resp = post(body, api_key, args.timeout)
            if "error" in resp:
                raise urllib.error.HTTPError(API_URL, resp["error"].get("code", 500) or 500,
                                             json.dumps(resp["error"])[:500], None, None)
            return resp, time.time() - t0, "response_format" in body
        except urllib.error.HTTPError as e:
            code = e.code if isinstance(e.code, int) else 500
            try:
                detail = e.read().decode("utf-8", "replace")[:800] if e.fp else str(e.msg)
            except Exception:
                detail = str(e.msg)
            last_err = f"HTTP {code}: {detail}"
            if code in (401, 402, 403):
                raise FatalAPIError(last_err)
            if code == 400 and "response_format" in body and re.search(r"schema|response_format|json", detail, re.I):
                state["no_schema"][model_key] = True
                body.pop("response_format")
                print(f"  [{model_key}] provider rejected the JSON schema; continuing without it", flush=True)
                continue
            if code not in RETRY_STATUS:
                break
            wait = float(e.headers.get("Retry-After", 0) or 0) if e.headers else 0
            time.sleep(max(wait, min(60, 2 ** attempt + random.random())))
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last_err = f"network: {e}"
            time.sleep(min(60, 2 ** attempt + random.random()))
    raise RuntimeError(last_err or "request failed")


# --------------------------------------------------------------------------------------
# Mock answers (pipeline testing without API calls or cost)
# --------------------------------------------------------------------------------------

def mock_response(item, model_key):
    rng = random.Random(hash((item["item_id"], model_key)) & 0xFFFFFFFF)
    skill = {"gemini-4-carbon": 0.55, "claude-fable-5.2": 0.7, "gpt-6.2-astra": 0.65}.get(model_key, 0.6)
    g, n = item["gold"], len(item["sentences"])
    if item["task"] == "main":
        hit = rng.random() < skill
        if g["contradiction"] and hit:
            ids = g["contradiction_ids"][:5]
            ans = {"explanation": "mock", "contradiction": "YES", "confidence": round(rng.uniform(0.6, 0.95), 2),
                   "sentences": [{"id": i, "confidence": round(rng.uniform(0.6, 0.95), 2)} for i in ids]}
            e = g["evidence_ids"][0]
            act = "delete" if g["contra_plug"] == "Insert" and rng.random() < 0.6 else "edit"
            orig = (g["repair"] or {}).get("original_text")
            repl = (orig if orig and rng.random() < 0.3 else item["sentences"][e - 1].replace(" not ", " ").replace(" no ", " some "))
            ans["repair"] = {"sentence_id": e, "action": act, "replacement": repl if act == "edit" else None}
        elif rng.random() < (0.25 if not g["contradiction"] else 0.5):
            ids = rng.sample(range(1, n + 1), min(2, n))
            ans = {"explanation": "mock", "contradiction": "YES", "confidence": round(rng.uniform(0.5, 0.8), 2),
                   "sentences": [{"id": i, "confidence": 0.6} for i in ids],
                   "repair": {"sentence_id": ids[0], "action": "edit", "replacement": item["sentences"][ids[0] - 1]}}
        else:
            ans = {"explanation": "mock", "contradiction": "NO", "confidence": round(rng.uniform(0.05, 0.4), 2),
                   "sentences": [], "repair": {"sentence_id": None, "action": "none", "replacement": None}}
    else:
        e = g["evidence_ids"][0]
        orig = g["repair"].get("original_text")
        ans = {"explanation": "mock", "sentence_id": e, "action": "edit",
               "replacement": orig if orig and rng.random() < skill * 0.5 else item["sentences"][e - 1] + " (revised)"}
    text = ("```json\n" if rng.random() < 0.1 else "") + json.dumps(ans)
    return {"model": MODELS[model_key]["id"] + "-mock", "provider": "mock",
            "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": sum(len(m["content"]) for m in item["messages"]) // 4,
                      "completion_tokens": 300,
                      "cost": (sum(len(m["content"]) for m in item["messages"]) / 3.6 * MODELS[model_key]["in"]
                               + 2000 * MODELS[model_key]["out"]) / 1e6}}, rng.uniform(1, 5), True


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------

def load_done(path):
    done = {}
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r.get("status") == "ok":
                    done[(r["item_id"], r["prompt_hash"])] = r
    return done


def estimate(items, cfg, out_tokens):
    tin = sum(sum(len(m["content"]) for m in it["messages"]) / 3.6 for it in items)
    return (tin * cfg["in"] + len(items) * out_tokens * cfg["out"]) / 1e6, tin


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--items", default="benchmark/test_items.jsonl")
    ap.add_argument("--results_dir", default="results")
    ap.add_argument("--models", default=",".join(MODELS), help=f"comma list of: {', '.join(MODELS)}")
    ap.add_argument("--model_id", action="append", default=[], metavar="NAME=OPENROUTER_ID",
                    help="override or add a model, e.g. claude-fable-5.2=anthropic/claude-fable-5.2-20261109")
    ap.add_argument("--tasks", default="main,oracle")
    ap.add_argument("--variants", default="zero_shot,few_shot")
    ap.add_argument("--limit", type=int, default=None, help="only N documents, half contradictory and half clean (prompt checks)")
    ap.add_argument("--budget", type=float, default=75.0, help="USD cap for this run")
    ap.add_argument("--est_output_tokens", type=int, default=2500, help="for the estimate (incl. reasoning)")
    ap.add_argument("--max_tokens", type=int, default=16000, help="per response, incl. reasoning tokens")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--retries", type=int, default=5)
    ap.add_argument("--reasoning_effort", choices=["minimal", "low", "medium", "high"], default=None,
                    help="request this reasoning effort; results are saved as a separate system "
                         "named <model>-<effort> (e.g. gpt-6.2-astra-high), so default runs are untouched")
    ap.add_argument("--dry_run", action="store_true", help="print the cost estimate and exit")
    ap.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    ap.add_argument("--mock", action="store_true", help="simulated answers, no API calls (for testing)")
    args = ap.parse_args()

    for spec in args.model_id:
        name, _, mid = spec.partition("=")
        MODELS.setdefault(name, {"in": 8.0, "out": 40.0})["id"] = mid
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    unknown = [m for m in models if m not in MODELS]
    if unknown:
        raise SystemExit(f"unknown model(s) {unknown}; known: {list(MODELS)} (or add with --model_id)")
    if args.reasoning_effort:
        renamed = []
        for m in models:
            key = f"{m}-{args.reasoning_effort}"
            MODELS[key] = {**MODELS[m], "reasoning": args.reasoning_effort}
            renamed.append(key)
        models = renamed

    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key and not (args.mock or args.dry_run):
        raise SystemExit("OPENROUTER_API_KEY is not set. In PowerShell:  $env:OPENROUTER_API_KEY = \"sk-or-...\"")

    items = [json.loads(l) for l in open(args.items, encoding="utf-8") if l.strip()]
    tasks, variants = set(args.tasks.split(",")), set(args.variants.split(","))
    items = [it for it in items if it["task"] in tasks and it["variant"] in variants]
    if args.limit:
        # balanced subset: alternate contradictory and clean documents (file order is all
        # contradictory first, so taking the first N would test no clean documents)
        src = {it["doc_id"]: it["gold"]["source"] for it in items}
        pos = [d for d in dict.fromkeys(it["doc_id"] for it in items) if src[d] == "pos"]
        neg = [d for d in dict.fromkeys(it["doc_id"] for it in items) if src[d] == "neg"]
        keep = [d for pair in zip(pos, neg) for d in pair] + pos[len(neg):] + neg[len(pos):]
        keep = set(keep[:args.limit])
        items = [it for it in items if it["doc_id"] in keep]

    results = Path(args.results_dir)
    results.mkdir(parents=True, exist_ok=True)
    plan, total_est = {}, 0.0
    print(f"{'model':18s} {'OpenRouter id':36s} {'done':>5s} {'to run':>6s} {'est. cost':>10s}")
    for m in models:
        done = load_done(results / f"{m}.jsonl")
        todo = [it for it in items if (it["item_id"], it["prompt_hash"]) not in done]
        cost, _ = estimate(todo, MODELS[m], args.est_output_tokens)
        plan[m] = todo
        total_est += cost
        print(f"{m:18s} {MODELS[m]['id']:36s} {len(items) - len(todo):5d} {len(todo):6d} {('$%.2f' % cost):>10s}")
    print(f"estimated total ${total_est:.2f} (assumes ~{args.est_output_tokens} output tokens per answer, "
          f"incl. reasoning); budget cap ${args.budget:.2f}" + ("  [MOCK: no API calls]" if args.mock else ""))
    if args.dry_run:
        return
    if not any(plan.values()):
        print("nothing to do: every item already has a response")
        return
    if total_est > args.budget:
        print(f"note: the estimate exceeds the budget; the run will stop at ${args.budget:.2f}")
    if args.mock:
        print("MOCK run: simulated answers and simulated costs; nothing is sent or charged.")
    elif not args.yes:
        if input("Proceed? [y/N] ").strip().lower() not in ("y", "yes"):
            return

    lock = threading.Lock()
    state = {"spent": 0.0, "stop": False, "no_schema": {}}

    for m in models:
        todo = plan[m]
        if not todo:
            continue
        cfg = MODELS[m]
        out_path = results / f"{m}.jsonl"
        stats = Counter()
        print(f"\n== {m} ({cfg['id']}): {len(todo)} requests", flush=True)

        def work(item):
            if state["stop"]:
                return None
            t_start = datetime.now(timezone.utc).isoformat(timespec="seconds")
            rec = {"item_id": item["item_id"], "doc_id": item["doc_id"], "task": item["task"],
                   "variant": item["variant"], "split": item["split"], "prompt_version": item["prompt_version"],
                   "prompt_hash": item["prompt_hash"], "model_key": m, "model_requested": cfg["id"],
                   "reasoning_effort": cfg.get("reasoning"),
                   "requested_at": t_start, "mock": bool(args.mock)}
            try:
                resp, latency, used_schema = (mock_response(item, m) if args.mock
                                              else call_model(item, m, cfg, args, api_key, state))
                choice = (resp.get("choices") or [{}])[0]
                content = (choice.get("message") or {}).get("content")
                usage = resp.get("usage") or {}
                cost = usage.get("cost")
                if cost is None:
                    cost = (usage.get("prompt_tokens", 0) * cfg["in"] + usage.get("completion_tokens", 0) * cfg["out"]) / 1e6
                rec.update({"model_returned": resp.get("model"), "provider": resp.get("provider"),
                            "latency_s": round(latency, 2), "finish_reason": choice.get("finish_reason"),
                            "used_json_schema": used_schema,
                            "usage": {"prompt_tokens": usage.get("prompt_tokens"),
                                      "completion_tokens": usage.get("completion_tokens"),
                                      "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")},
                            "cost_usd": float(cost or 0.0), "raw": content})
                try:
                    parsed, warns = normalise(item["task"], extract_json(content), len(item["sentences"]))
                    rec.update({"status": "ok", "parsed": parsed, "warnings": warns})
                except (ValueError, json.JSONDecodeError, AttributeError) as e:
                    rec.update({"status": "parse_error", "error": str(e)[:300]})
            except FatalAPIError as e:
                state["stop"] = True
                rec.update({"status": "api_error", "error": str(e)[:500]})
                print(f"  FATAL: {e}  (check the key and your OpenRouter credits)", flush=True)
            except Exception as e:
                rec.update({"status": "api_error", "error": str(e)[:500]})
            with lock:
                state["spent"] += rec.get("cost_usd", 0.0)
                if state["spent"] >= args.budget and not state["stop"]:
                    state["stop"] = True
                    print(f"  budget of ${args.budget:.2f} reached; stopping after in-flight requests", flush=True)
                with open(out_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                stats[rec["status"]] += 1
                n = sum(stats.values())
                if n % 10 == 0 or n == len(todo):
                    print(f"  {n}/{len(todo)}  ok={stats['ok']} parse_err={stats['parse_error']} "
                          f"api_err={stats['api_error']}  spent=${state['spent']:.2f}", flush=True)
            return rec

        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            for fut in as_completed([pool.submit(work, it) for it in todo]):
                fut.result()
        if state["stop"]:
            break

    print(f"\nspent this run: ${state['spent']:.2f}. Results in {results}/. "
          "Re-run the same command to retry failed items (successful ones are skipped).")


if __name__ == "__main__":
    sys.exit(main())