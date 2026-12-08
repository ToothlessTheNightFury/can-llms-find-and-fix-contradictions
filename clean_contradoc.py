#!/usr/bin/env python3
"""
clean_contradoc.py -- Script (i): clean ContraDoc and produce sentence-labelled splits.

What it does
  1. Repairs text encoding (mojibake such as "â€”") with ftfy and normalises whitespace.
  2. Repairs "glued" sentence boundaries (e.g. "arrival.To move"), the artefact that marks
     edited sentences in ContraDoc, and records where every repair was made.
  3. Splits each document into sentences (pysbd) with character offsets.
  4. Labels sentences:  CONTRADICTION (1) = the evidence sentence + every `ref sentences`
     sentence that it conflicts with;  NO_CONTRADICTION (0) = everything else.
     Every sentence of a `neg` document is 0.
  5. Marks `labels_complete=False` for positive documents whose contradiction partner is
     unknown (non-intra scope with no / unmatched refs). Training skips those documents;
     evaluation scores them on the evidence sentence only.
  6. Groups versions of the same base document (shared ID prefix OR near-duplicate text)
     and makes a grouped 70/15/15 train/val/test split so no base text straddles splits.
  7. Reports the size of the spacing leak and a spacing-only baseline.
  8. (v2) Removes document-level source markers that separated contradictory from clean
     documents: CNN datelines ("LONDON, England (CNN) --"), the "E-mail to a friend" footer
     and the copyright/promo text after it, WikiText section headings, and paragraph breaks
     (clean story/wiki documents had them, contradictory ones mostly did not). Every document
     becomes one flat paragraph.
  9. (v2) Leak audit: classifiers that see only formatting / surface features try to tell
     contradictory from clean documents (should be near AUROC 0.5), and a sentence-only
     classifier with no document context tries to find contradicting sentences (measures how
     much the GPT-4 writing style of edits gives away).

Usage
  python clean_contradoc.py --input ContraDoc.json --out_dir data_clean_v2

Requires: pip install ftfy pysbd scikit-learn numpy
"""
import argparse
import json
import math
import random
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import warnings
warnings.filterwarnings("ignore", category=SyntaxWarning)  # pysbd has old regex strings

import ftfy
import numpy as np
import pysbd

CLEANING_VERSION = 2

# --------------------------------------------------------------------------------------
# Text repair
# --------------------------------------------------------------------------------------

# A lowercase letter / digit / closing bracket, then sentence-final punctuation, an optional
# closing quote, then an uppercase letter with no space:  "arrival.To", "said.\"He"
# Initialisms such as "U.S.Army" are untouched because the char before the period is upper-case.
GLUE_RE = re.compile(r'(?<=[a-z0-9%)\]])([.!?]["”’)\]]?)(?=[A-Z])')

# Tokens ending in a lowercase letter + "." that are legitimately followed by a capital.
GLUE_EXCEPTIONS = ("Ph.", "e.g.", "i.e.", "a.m.", "p.m.", "vs.", "etc.")


def fix_encoding(text: str) -> str:
    text = ftfy.fix_text(text, normalization="NFC")
    text = text.replace(" ", " ").replace("​", "")
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()


def _pair_spaced_quotes(line: str) -> str:
    """WikiText writes quotes as standalone tokens: ' " Dive " '. Pair every double quote in the
    paragraph left to right: drop the space after an opening quote and before a closing one.
    Skip the paragraph if the count is odd (pairing would be ambiguous)."""
    marks = [m.start() for m in re.finditer('"', line)]
    if not marks or len(marks) % 2:
        return line
    chars = list(line)
    drop = set()
    for k, i in enumerate(marks):
        if k % 2 == 0 and i + 1 < len(chars) and chars[i + 1] == " ":
            drop.add(i + 1)
        elif k % 2 == 1 and i > 0 and chars[i - 1] == " ":
            drop.add(i - 1)
    return "".join(c for n, c in enumerate(chars) if n not in drop)


def strip_headings(text: str) -> str:
    """Drop WikiText section headings ("= = History = =") and empty "= =" markers, in every
    document (some contradictory wiki documents are not tokenised but still carry markers).
    Headings are short and never contain sentence punctuation; the limits stop the pattern
    from swallowing ordinary sentences."""
    t = re.sub(r"(?:^|(?<=\s))(?:= )+(?:[^=\n.!?]|\.(?=\S)){1,100}?(?: =)+(?=\s|$)", "\n", text)
    t = re.sub(r"(?:^|(?<=\s))=(?: =)+(?=\s|$)", "\n", t)
    # stray "=" left at a line edge by headings broken across lines ("criticized. =\n\n= Plot =")
    t = re.sub(r"[ \t]*(?:= ?)+[ \t]*(?=\n|$)", "", t)
    return re.sub(r"(?:(?<=\n)|^)[ \t]*(?:= ?)+[ \t]*", "", t)


def detokenize(text: str) -> str:
    """Undo WikiText-style tokenisation ("Oxford 's", "2 @,@ 180", "( 1941 )", "= = History = =").
    Wiki documents are tokenised but the GPT-4-written edits mostly are not, so without this the
    edited sentence is identifiable by style alone. Applied to every document so styles match."""
    t = text
    t = t.replace(" @-@ ", "-").replace(" @,@ ", ",").replace(" @.@ ", ".")
    t = re.sub(r"(?<=\w) - (?=\w)", "-", t)                                      # four - hour -> four-hour
    t = re.sub(r"(?<=s) ['’](?=[\s,.;:!?)])", "'", t)                              # soldiers ' sleep -> soldiers' sleep
    t = re.sub(r"(?<=\w) ['’] ?(s|t|re|ve|ll|d|m)\b", r"'\1", t)                  # Mexico ' s / doesn 't
    t = re.sub(r" (['’](?:s|re|ve|ll|d|m)|n['’]t)\b", r"\1", t)                   # Oxford 's -> Oxford's
    t = "\n".join(_pair_spaced_quotes(line) for line in t.split("\n"))            # " quoted " -> "quoted"
    t = re.sub(r" ([,.;:!?%])(?=\s|$)", r"\1", t)                                # word , word -> word, word
    t = re.sub(r"([(\[{]) ", r"\1", t)
    t = re.sub(r" ([)\]}])", r"\1", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" *\n+ *", "\n", t)
    return t.strip()


# --- v2: document-level source markers -------------------------------------------------

CNN_DATELINE_RE = re.compile(r"^\s*(?:[A-Z][A-Za-z.'\- ]*,\s*)*[A-Z][A-Za-z.'\- ]*\s*\(CNN\)\s*--\s*")
CNN_BARE_RE = re.compile(r"^\s*\(CNN\)\s*--\s*")
FOOTER_RE = re.compile(r"\s*E-mail to a friend\s*\.?", re.IGNORECASE)
CONTRIB_RE = re.compile(r"[^.!?]*contributed to this report\.")
COPYRIGHT_RE = re.compile(r"\s*Copyright\s*(?:©\s*)?\d{4}[^.]*\.\s*All rights reserved\.\s*"
                          r"(?:This material may not be published[^.]*\.)?", re.IGNORECASE)


def strip_boilerplate(text: str):
    """Remove news source markers that only clean (neg) documents carry.
    Returns (text, list_of_removed_marker_names)."""
    removed = []
    t, n = CNN_DATELINE_RE.subn("", text, count=1)
    if not n:
        t, n = CNN_BARE_RE.subn("", t, count=1)
    if n:
        removed.append("cnn_dateline")
    m = FOOTER_RE.search(t)
    if m:
        # everything after the footer is promo/copyright; keep only a reporter-credit line,
        # since contradictory documents also end with such lines
        tail = t[m.end():]
        credit = CONTRIB_RE.search(tail)
        t = t[:m.start()].rstrip() + ((" " + credit.group(0).strip()) if credit else "")
        removed.append("email_footer")
    t, n = COPYRIGHT_RE.subn(" ", t)
    if n:
        removed.append("copyright")
    return t.strip(), removed


def flatten_paragraphs(text: str) -> str:
    """Join paragraphs into one: paragraph breaks were a document-level cue."""
    return re.sub(r"\s*\n+\s*", " ", text).strip()


def fix_spaced_punct(text: str) -> str:
    """Stray "word , word" / "( x )" spacing appears in ~1% of untouched sentences but never in
    edited ones, a weak reverse cue. Normalise it everywhere (after detokenisation)."""
    t = re.sub(r" ([,;:.!?])(?=\s|$)", r"\1", text)
    t = re.sub(r"\( ", "(", t)
    return re.sub(r" \)", ")", t)


TOKENISED_RE = re.compile(r" (?:,|'s|n't|@[,.-]@|\.) ")


def is_tokenised(text: str) -> bool:
    """WikiText-style documents have many space-separated punctuation tokens."""
    return len(TOKENISED_RE.findall(text)) >= 3


def fix_missing_period(text: str, evidence: str):
    """Some inserted evidence sentences have no final punctuation and run into the next sentence
    ("Watson seek help immediately Mrs. Hudson says ..."). Add the period back.
    Returns (text, evidence, fixed?)."""
    ev = evidence.rstrip()
    if not ev or not ev[-1].isalnum():
        return text, evidence, False
    i = text.find(ev)
    if i < 0 or text.find(ev, i + 1) >= 0:
        return text, evidence, False
    j = i + len(ev)
    if re.match(r"\s+[\"“‘(]?[A-Z]", text[j:]):
        return text[:j] + "." + text[j:], ev + ".", True
    return text, evidence, False


def fix_glue(text: str):
    """Insert a space at glued sentence boundaries.
    Returns (fixed_text, positions) where positions are indices in fixed_text of the inserted spaces."""
    out, positions, last = [], [], 0
    for m in GLUE_RE.finditer(text):
        end = m.end()
        # skip known abbreviations like "Ph.D"
        head = text[max(0, m.start() - 4):end]
        if any(head.endswith(exc) for exc in GLUE_EXCEPTIONS):
            continue
        out.append(text[last:end])
        cur_len = sum(len(p) for p in out)
        positions.append(cur_len)          # index of the space we are about to add
        out.append(" ")
        last = end
    out.append(text[last:])
    return "".join(out), positions


def clean_snippet(s: str, tokenised: bool) -> str:
    """Clean an evidence / ref string the same way as its document's text."""
    s = fix_encoding(s)
    if tokenised:
        s = detokenize(s)
    s = fix_spaced_punct(s)
    s = flatten_paragraphs(s)
    s, _ = fix_glue(s)
    return s


def key(s: str) -> str:
    """Matching key: case-folded alphanumerics only (robust to quotes/spacing/punctuation)."""
    return re.sub(r"\W+", "", s.casefold())


# --------------------------------------------------------------------------------------
# Sentence splitting with offsets
# --------------------------------------------------------------------------------------

_SEG = pysbd.Segmenter(language="en", clean=False)


def split_sentences(text: str):
    """Return list of (sentence_text, start, end) with text[start:end] == sentence_text."""
    spans, cursor = [], 0
    for chunk in text.split("\n"):            # paragraph breaks are always boundaries
        for sent in _SEG.segment(chunk):
            sent = sent.strip()
            if not sent:
                continue
            start = text.find(sent, cursor)
            if start < 0:                      # should not happen; fall back to fuzzy locate
                raise RuntimeError(f"cannot locate sentence: {sent[:60]!r}")
            end = start + len(sent)
            spans.append((sent, start, end))
            cursor = end
    return spans


# --------------------------------------------------------------------------------------
# Matching evidence / ref strings to document sentences
# --------------------------------------------------------------------------------------

MIN_CONTAIN = 15      # min key length for substring-based matching
FUZZY_MIN = 0.90      # min SequenceMatcher ratio for fuzzy matching


def match_target(target: str, sent_keys):
    """Map an evidence/ref string to document sentence indices.
    Returns (indices, method). Empty indices means no match."""
    tk = key(target)
    if not tk:
        return [], "empty"
    # 1. exact
    exact = [i for i, k in enumerate(sent_keys) if k == tk]
    if exact:
        return exact[:1], "exact"
    # 2. target inside one document sentence (splitter merged two sentences)
    if len(tk) >= MIN_CONTAIN:
        inside = [i for i, k in enumerate(sent_keys) if tk in k]
        if inside:
            return inside[:1], "contained"
    # 3. target spans several document sentences (multi-sentence ref)
    parts = [i for i, k in enumerate(sent_keys) if len(k) >= MIN_CONTAIN and k in tk]
    if parts and sum(len(sent_keys[i]) for i in parts) >= 0.9 * len(tk):
        return parts, "spans"
    # 4. fuzzy, per piece of the target
    hits = []
    for piece, _, _ in split_sentences(target):
        pk = key(piece)
        if len(pk) < MIN_CONTAIN:
            continue
        best, best_i = 0.0, None
        for i, k in enumerate(sent_keys):
            sm = SequenceMatcher(None, pk, k, autojunk=False)
            if sm.real_quick_ratio() < FUZZY_MIN or sm.quick_ratio() < FUZZY_MIN:
                continue
            r = sm.ratio()
            if r > best:
                best, best_i = r, i
        if best_i is not None and best >= FUZZY_MIN:
            hits.append(best_i)
    if hits:
        return sorted(set(hits)), "fuzzy"
    return [], "none"


def as_list(v):
    if v is None:
        return []
    if isinstance(v, str):
        return [x.strip() for x in v.split(",") if x.strip()] if "," in v and len(v) < 40 else [v]
    out = []
    for x in v:
        out.extend(as_list(x))
    return out


def refs_as_list(v):
    if not v:
        return []
    return [v] if isinstance(v, str) else [r for r in v if r]


# --------------------------------------------------------------------------------------
# Grouping for leak-free splits
# --------------------------------------------------------------------------------------

def base_id(doc_id: str) -> str:
    m = re.match(r"^(\d+)_", doc_id)
    return m.group(1) if m else doc_id


def shingles(text: str, n: int = 8):
    w = re.findall(r"\w+", text.lower())
    return {tuple(w[i:i + n]) for i in range(max(1, len(w) - n + 1))}


class UnionFind:
    def __init__(self, items):
        self.p = {x: x for x in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def make_groups(docs, jaccard_threshold=0.3):
    ids = [d["id"] for d in docs]
    uf = UnionFind(ids)
    by_base = defaultdict(list)
    for d in docs:
        by_base[base_id(d["id"])].append(d["id"])
    for members in by_base.values():
        for m in members[1:]:
            uf.union(members[0], m)
    sh = {d["id"]: shingles(d["text"]) for d in docs}
    n_text_links = 0
    for i, a in enumerate(ids):
        sa = sh[a]
        for b in ids[i + 1:]:
            sb = sh[b]
            inter = len(sa & sb)
            if inter and inter / len(sa | sb) > jaccard_threshold and uf.find(a) != uf.find(b):
                uf.union(a, b)
                n_text_links += 1
    return {i: uf.find(i) for i in ids}, n_text_links


def grouped_split(docs, fracs, seed):
    """Grouped split, stratified by pos/neg so each split keeps the overall balance."""
    groups = defaultdict(list)
    for d in docs:
        groups[d["group_id"]].append(d)
    gids = sorted(groups)
    rng = random.Random(seed)
    rng.shuffle(gids)
    gids.sort(key=lambda g: -len(groups[g]))          # place big groups first (stable w.r.t. shuffle)
    names = ["train", "val", "test"]
    totals = Counter(d["source"] for d in docs)
    targets = [{s: f * totals[s] for s in totals} for f in fracs]
    counts = [Counter() for _ in fracs]
    assign = {}
    for g in gids:
        comp = Counter(d["source"] for d in groups[g])

        def deficit(j):
            return sum(n * (targets[j][s] - counts[j][s]) / max(targets[j][s], 1) for s, n in comp.items())
        k = max(range(3), key=deficit)
        assign[g] = names[k]
        counts[k].update(comp)
    for d in docs:
        d["split"] = assign[d["group_id"]]


# --------------------------------------------------------------------------------------
# Spacing-only baseline
# --------------------------------------------------------------------------------------

def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def spacing_baseline(docs):
    """Predict CONTRADICTION for every sentence touching a repaired glue point."""
    tp = fp = fn = 0
    for d in docs:
        if not d["labels_complete"]:
            continue
        for s in d["sentences"]:
            tp += s["label"] and s["had_artifact"]
            fp += (not s["label"]) and s["had_artifact"]
            fn += s["label"] and not s["had_artifact"]
    sp, sr, sf = prf(tp, fp, fn)
    dtp = dfp = dfn = dtn = 0
    ev_hit = ev_n = 0
    for d in docs:
        pred = any(s["had_artifact"] for s in d["sentences"])
        gold = d["source"] == "pos"
        dtp += pred and gold; dfp += pred and not gold
        dfn += (not pred) and gold; dtn += (not pred) and not gold
        if gold:
            ev_n += 1
            ev_hit += any(s["is_evidence"] and s["had_artifact"] for s in d["sentences"])
    dp, dr, df = prf(dtp, dfp, dfn)
    return {
        "sentence_precision": sp, "sentence_recall": sr, "sentence_f1": sf,
        "doc_accuracy": (dtp + dtn) / max(1, len(docs)),
        "doc_precision": dp, "doc_recall": dr, "doc_f1": df,
        "evidence_sentence_has_glue_rate": ev_hit / max(1, ev_n),
    }


# --------------------------------------------------------------------------------------
# v2: leak audit
# --------------------------------------------------------------------------------------

SURFACE_CHARS = ',.;:!?"\'“”‘’()-–—%$'


def surface_features(d):
    t = d["text"]
    n = max(len(t), 1)
    lens = [len(s["text"]) for s in d["sentences"]] or [0]
    f = [math.log(n), math.log(len(d["sentences"]) + 1), float(np.mean(lens)), float(np.std(lens)),
         1000 * sum(c.isdigit() for c in t) / n, 1000 * sum(c.isupper() for c in t) / n,
         1000 * sum(ord(c) > 127 for c in t) / n]
    f += [1000 * t.count(c) / n for c in SURFACE_CHARS]
    f += [float(d["doc_type"] == k) for k in ("news", "wiki", "story")]
    return f


def leak_audit(train_docs, eval_docs):
    """Fit on train, score on held-out (val+test). Near-0.5 document AUROC = no document-level leak."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score, roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    def auc_by_type(y, p, docs):
        res = {"all": round(float(roc_auc_score(y, p)), 3)}
        for t in ("news", "wiki", "story"):
            idx = [i for i, d in enumerate(docs) if d["doc_type"] == t]
            yy = [y[i] for i in idx]
            if 0 < sum(yy) < len(yy):
                res[t] = round(float(roc_auc_score(yy, [p[i] for i in idx])), 3)
        return res

    ytr = [d["source"] == "pos" for d in train_docs]
    yev = [d["source"] == "pos" for d in eval_docs]
    out = {}

    clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000, C=1.0))
    clf.fit([surface_features(d) for d in train_docs], ytr)
    out["doc_surface_features_auroc"] = auc_by_type(
        yev, clf.predict_proba([surface_features(d) for d in eval_docs])[:, 1], eval_docs)

    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    lr = LogisticRegression(max_iter=5000, C=4.0).fit(vec.fit_transform([d["text"] for d in train_docs]), ytr)
    out["doc_word_tfidf_auroc"] = auc_by_type(
        yev, lr.predict_proba(vec.transform([d["text"] for d in eval_docs]))[:, 1], eval_docs)

    # sentence-only: no document context at all
    tr_s = [(s["text"], s["label"]) for d in train_docs if d["labels_complete"] for s in d["sentences"]]
    vec_s = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=3, sublinear_tf=True)
    lr_s = LogisticRegression(max_iter=5000, C=2.0, class_weight="balanced")
    lr_s.fit(vec_s.fit_transform([t for t, _ in tr_s]), [y for _, y in tr_s])
    ys, ps, top1, n_pos = [], [], 0, 0
    for d in eval_docs:
        p = lr_s.predict_proba(vec_s.transform([s["text"] for s in d["sentences"]]))[:, 1]
        if d["labels_complete"]:
            ys += [s["label"] for s in d["sentences"]]
            ps += p.tolist()
        if d["source"] == "pos":
            n_pos += 1
            top1 += d["sentences"][int(np.argmax(p))]["is_evidence"]
    out["sentence_only_char_tfidf"] = {
        "sent_auroc": round(float(roc_auc_score(ys, ps)), 3),
        "sent_ap": round(float(average_precision_score(ys, ps)), 3),
        "sent_ap_chance": round(float(np.mean(ys)), 3),
        "localize_top1": round(top1 / max(n_pos, 1), 3),
    }
    return out


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------

def process_doc(doc_id, entry, source, log):
    raw = entry["text"]
    text = fix_encoding(raw)
    encoding_changed = text != re.sub(r"\s+", " ", raw).strip()
    text, boilerplate_removed = strip_boilerplate(text)
    text = strip_headings(text)
    tokenised = is_tokenised(text)
    if tokenised:
        text = detokenize(text)
    text = fix_spaced_punct(text)
    had_paragraph_breaks = "\n" in text
    text = flatten_paragraphs(text)

    period_fixed = False
    ev = None
    if source == "pos":
        ev = fix_encoding(entry["evidence"])
        if tokenised:
            ev = detokenize(ev)
        ev = flatten_paragraphs(fix_spaced_punct(ev))
        text, ev, period_fixed = fix_missing_period(text, ev)
        ev, _ = fix_glue(ev)

    text, glue_pos = fix_glue(text)
    spans = split_sentences(text)
    glue_set = set(glue_pos)

    sentences = []
    for sent, st, en in spans:
        # a repaired boundary sits right before the sentence start or right after its end
        had_artifact = (st - 1) in glue_set or en in glue_set
        sentences.append({"text": sent, "start": st, "end": en, "label": 0,
                          "is_evidence": False, "is_ref": False, "had_artifact": had_artifact})
    sent_keys = [key(s["text"]) for s in sentences]

    rec = {
        "id": doc_id, "source": source, "doc_type": entry.get("doc_type"),
        "contra_plug": entry.get("contra_plug"),
        "contra_type": as_list(entry.get("contra_type")),
        "scope": as_list(entry.get("scope")),
        "text": text, "n_glue_fixes": len(glue_pos), "missing_period_fixed": period_fixed,
        "encoding_changed": encoding_changed, "detokenized": tokenised,
        "boilerplate_removed": boilerplate_removed, "had_paragraph_breaks": had_paragraph_breaks,
        "evidence": None, "refs": [], "match_methods": {},
    }

    labels_complete = True
    if source == "pos":
        rec["evidence"] = ev
        idx, how = match_target(ev, sent_keys)
        rec["match_methods"]["evidence"] = how
        if not idx:
            log.append({"id": doc_id, "what": "evidence", "text": ev})
            return None                                   # cannot label: drop document
        for i in idx:
            sentences[i]["label"] = 1
            sentences[i]["is_evidence"] = True
        if period_fixed:   # the run-on boundary is an artefact on both sides, like a glue point
            sentences[idx[-1]]["had_artifact"] = True
            if idx[-1] + 1 < len(sentences):
                sentences[idx[-1] + 1]["had_artifact"] = True

        refs = [clean_snippet(r, tokenised) for r in refs_as_list(entry.get("ref sentences"))]
        rec["refs"] = refs
        ref_ok = True
        for j, r in enumerate(refs):
            ridx, rhow = match_target(r, sent_keys)
            rec["match_methods"][f"ref{j}"] = rhow
            if not ridx:
                ref_ok = False
                log.append({"id": doc_id, "what": f"ref{j}", "text": r})
            for i in ridx:
                sentences[i]["label"] = 1
                sentences[i]["is_ref"] = True

        intra_only = rec["scope"] and all(s == "intra" for s in rec["scope"])
        if not refs and not intra_only:
            labels_complete = False          # the other half of the contradiction is unknown
        if refs and not ref_ok:
            labels_complete = False

    rec["sentences"] = sentences
    rec["labels_complete"] = labels_complete
    rec["n_pos"] = sum(s["label"] for s in sentences)
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="path to ContraDoc.json")
    ap.add_argument("--out_dir", default="data_clean_v2")
    ap.add_argument("--skip_audit", action="store_true", help="skip the leak audit (saves ~1 min)")
    ap.add_argument("--split", default="0.70,0.15,0.15", help="train,val,test fractions (by document, grouped)")
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    fracs = [float(x) for x in args.split.split(",")]
    assert len(fracs) == 3 and abs(sum(fracs) - 1) < 1e-6, "--split must be three fractions summing to 1"

    raw = json.load(open(args.input, encoding="utf-8"))
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    log, docs = [], []
    for source in ("pos", "neg"):
        for doc_id, entry in raw.get(source, {}).items():
            rec = process_doc(doc_id, entry, source, log)
            if rec is not None:
                docs.append(rec)

    group_of, n_text_links = make_groups(docs)
    for d in docs:
        d["group_id"] = group_of[d["id"]]
    grouped_split(docs, fracs, args.seed)

    for name in ("train", "val", "test"):
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for d in docs:
                if d["split"] == name:
                    f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with open(out / "unmatched.jsonl", "w", encoding="utf-8") as f:
        for r in log:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ---------------- report ----------------
    def summary(ds):
        c = Counter()
        for d in ds:
            c["docs"] += 1
            c[f"docs_{d['source']}"] += 1
            c["sentences"] += len(d["sentences"])
            c["pos_sentences"] += d["n_pos"]
            c["labels_incomplete"] += not d["labels_complete"]
        return dict(c)

    method_counts = Counter(m for d in docs for m in d["match_methods"].values())
    glue = {src: {"docs": sum(1 for d in docs if d["source"] == src),
                  "docs_with_fix": sum(1 for d in docs if d["source"] == src and d["n_glue_fixes"]),
                  "fixes": sum(d["n_glue_fixes"] for d in docs if d["source"] == src)}
            for src in ("pos", "neg")}
    report = {
        "cleaning_version": CLEANING_VERSION,
        "input_counts": {k: len(v) for k, v in raw.items()},
        "boilerplate_removed": {src: dict(Counter(m for d in docs if d["source"] == src
                                                  for m in d["boilerplate_removed"])) for src in ("pos", "neg")},
        "docs_with_paragraph_breaks_flattened": {src: sum(d["had_paragraph_breaks"] for d in docs if d["source"] == src)
                                                 for src in ("pos", "neg")},
        "dropped_unmatched_evidence": sum(1 for r in log if r["what"] == "evidence"),
        "unmatched_refs": sum(1 for r in log if r["what"] != "evidence"),
        "match_methods": dict(method_counts),
        "docs_with_encoding_repair": sum(d["encoding_changed"] for d in docs),
        "docs_detokenized": dict(Counter(d["doc_type"] for d in docs if d["detokenized"])),
        "evidence_missing_period_repairs": sum(d["missing_period_fixed"] for d in docs),
        "glue_repairs": glue,
        "groups": len({d["group_id"] for d in docs}),
        "groups_linked_by_text_similarity": n_text_links,
        "splits": {s: summary([d for d in docs if d["split"] == s]) for s in ("train", "val", "test")},
        "split_doc_types": {s: dict(Counter(d["doc_type"] for d in docs if d["split"] == s))
                            for s in ("train", "val", "test")},
        "spacing_only_baseline_after_cleaning_input": {
            s: spacing_baseline([d for d in docs if d["split"] == s]) for s in ("train", "val", "test")},
    }
    if not args.skip_audit:
        print("running leak audit ...", flush=True)
        report["leak_audit"] = leak_audit([d for d in docs if d["split"] == "train"],
                                          [d for d in docs if d["split"] != "train"])
    json.dump(report, open(out / "cleaning_report.json", "w"), indent=2)

    print(json.dumps({k: report[k] for k in ("input_counts", "dropped_unmatched_evidence", "unmatched_refs",
                                             "match_methods", "docs_with_encoding_repair", "docs_detokenized",
                                             "evidence_missing_period_repairs", "glue_repairs",
                                             "groups", "splits")}, indent=2))
    print("\nSpacing-only baseline (test split):")
    print(json.dumps(report["spacing_only_baseline_after_cleaning_input"]["test"], indent=2))
    if "leak_audit" in report:
        la = report["leak_audit"]
        print("\nLeak audit (fit on train, scored on val+test; 0.5 = no leak):")
        print("  document, surface features only  AUROC", la["doc_surface_features_auroc"])
        print("  document, word TF-IDF             AUROC", la["doc_word_tfidf_auroc"])
        print("  sentence only, no context        ", la["sentence_only_char_tfidf"])
        for t in ("all", "news", "wiki", "story"):
            worst = max(la[k].get(t, 0.5) for k in ("doc_surface_features_auroc", "doc_word_tfidf_auroc"))
            if worst > 0.65:
                note = (" Known dataset property: clean news articles are mostly 2004-2008 CNN stories, "
                        "contradictory ones 2012-2016, so era/topic words separate them. Treat news "
                        "Detect scores as confounded; Localize (ranking within a document) is unaffected."
                        if t == "news" else "")
                print(f"  WARNING [{t}]: a document-level classifier reaches AUROC {worst:.2f} without "
                      f"reading for contradictions.{note}")
    print(f"\nWrote {out}/train.jsonl, val.jsonl, test.jsonl, cleaning_report.json, unmatched.jsonl")


if __name__ == "__main__":
    sys.exit(main())