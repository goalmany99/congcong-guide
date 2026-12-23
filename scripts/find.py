"""Read-only resolver for public Congcong catalogue entries. No package dependencies.

Works online against the official catalogue and uses the shipped local title index
only to shortlist candidates when the user has not narrowed the book. Every URL in
a result is verified against the live site before it is returned.
"""
import argparse
import concurrent.futures
import json
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

ROOT = "https://d3nmsqi4n72idj.cloudfront.net/"
LIMIT = 2 * 1024 * 1024
PER_TIMEOUT = 7
BUDGET = 22
BASE_DIR = Path(__file__).resolve().parent.parent
LEAF = {"lesson": "outline.json", "exam": "outline.json", "reading": "passages.json", "story": "stories.json"}
SECTION = {"lesson": "lesson", "exam": "lesson", "reading": "reading", "story": "stories"}
DEADLINE = None


class StayHere(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def remaining():
    return BUDGET if DEADLINE is None else DEADLINE - time.monotonic()


def get(path, html=False):
    wait = min(PER_TIMEOUT, remaining())
    if wait <= 0:
        raise TimeoutError("time budget exceeded")
    request = urllib.request.Request(ROOT + path, headers={"Accept": "text/html" if html else "application/json"})
    with urllib.request.build_opener(StayHere()).open(request, timeout=wait) as resp:
        if resp.status != 200:
            raise ValueError("status")
        if html:
            if resp.headers.get_content_type() != "text/html":
                raise ValueError("not html")
            return ROOT + path
        raw = resp.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("too large")
        return json.loads(raw.decode("utf-8"))


def ident(s):
    if not isinstance(s, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", s):
        raise ValueError("bad identifier")
    return s


def norm(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s or "").lower())


def label(b):
    return dict(book=b["id"], title=b.get("fullName") or b["id"],
                system=b.get("schoolSystem") or "6-3", legacy=bool(b.get("supersededBy")))


def load_json_asset(name, default):
    path = BASE_DIR / "references" / name
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def load_aliases():
    data = load_json_asset("aliases.json", {})
    pairs = []
    for group in data.get("aliases", []):
        to_term = norm(group.get("to", ""))
        if not to_term:
            continue
        for frm in group.get("from", []):
            nf = norm(frm)
            if nf and nf != to_term:
                pairs.append((nf, to_term, frm, group.get("to", "")))
    pairs.sort(key=lambda item: len(item[0]), reverse=True)
    return pairs


def expand_terms(topic, aliases):
    """Return [(normalized term, original text, source)] with direct text first."""
    nt = norm(topic)
    if not nt:
        return []
    terms = [(nt, topic, "direct")]
    seen = {nt}
    # Prefer the longest matching colloquial phrase (e.g. 每份分得同样多 over 同样多).
    for nf, to_term, _, to_raw in aliases:
        if nf in nt and to_term not in seen:
            seen.add(to_term)
            terms.append((to_term, to_raw, "alias"))
    return terms


def levenshtein(a, b):
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def title_segments(title):
    parts = [p for p in re.split(r"[：:，,、（）()·\s/]+", title or "") if p]
    if title and title not in parts:
        parts.append(title)
    return parts


def fuzzy_score(term_norm, title):
    """Small typo tolerance for titles; only meaningful for topics of 4+ characters."""
    if len(term_norm) < 4 or not title:
        return 0
    limit = 1 if len(term_norm) <= 9 else 2
    if limit > max(1, len(term_norm) // 4):
        limit = 1
    best = 99
    for segment in title_segments(title):
        nseg = norm(segment)
        if not nseg or abs(len(nseg) - len(term_norm)) > limit:
            continue
        best = min(best, levenshtein(term_norm, nseg))
    if best <= limit:
        return max(10, 45 - best * 7)
    return 0


def score_row(terms, title, unit_title):
    """Score a row against direct and alias terms. Returns (score, extra info)."""
    t = norm(title)
    u = norm(unit_title)
    best = 0
    via = None
    for term, _, source in terms:
        if term == t:
            score = 100
        elif term in t:
            score = 80
        elif u and term == u:
            score = 70
        elif u and term in u:
            score = 60
        else:
            score = 0
        if score > best:
            best, via = score, source
    return best, via


def fuzzy_row(terms, title, unit_title):
    best = 0
    for term, _, _ in terms:
        best = max(best, fuzzy_score(term, title))
        if unit_title:
            units = [x for x in re.split(r"[：:，,、（）()·\s]+", unit_title) if x]
            for segment in units:
                nseg = norm(segment)
                if len(term) >= 4 and nseg and abs(len(nseg) - len(term)) <= 1:
                    dist = levenshtein(term, nseg)
                    if dist <= 1:
                        best = max(best, 45 - dist * 7)
    return best


def story_source(book, index):
    return ident(book.get("storySourceId") or book["id"])


def entries(b, a, index, terms):
    """Load one candidate book's catalogue and return matched rows (unverified pages)."""
    code = ident(b["id"])
    home = b
    if a.kind == "story":
        code = story_source(b, index)
        home = index.get(code, b)
        if not home.get("hasStories"):
            return []
    if a.kind == "reading" and not b.get("hasPassages"):
        return []
    leaf = "outline.json" if a.kind in ("lesson", "exam") else LEAF[a.kind]
    obj = get("data/books/" + code + "/" + leaf)
    if obj.get("bookId") != code:
        raise ValueError("inconsistent book")
    out = []
    if a.kind == "exam":
        rows = [dict(id=u["examLessonId"], title=u["title"], unitNumber=u.get("unit_number"), unitTitle=u["title"])
                for u in obj.get("units", []) if u.get("examLessonId")]
    elif a.kind == "lesson":
        rows = obj.get("lessons", [])
    else:
        rows = obj.get(LEAF[a.kind].split(".")[0], [])

    indexed_rows = []
    for row in rows:
        if a.unit is not None and row.get("unitNumber") != a.unit:
            continue
        if terms:
            score, via = score_row(terms, row.get("title", ""), row.get("unitTitle", ""))
            if score:
                indexed_rows.append((score, via, None, row))
        else:
            indexed_rows.append((1, None, None, row))
    if terms and not indexed_rows:
        for row in rows:
            if a.unit is not None and row.get("unitNumber") != a.unit:
                continue
            score = fuzzy_row(terms, row.get("title", ""), row.get("unitTitle", ""))
            if score:
                indexed_rows.append((score, None, "fuzzy", row))

    for score, via, kind_hint, row in indexed_rows:
        rid = ident(row["id"])
        section = SECTION[a.kind]
        item = dict(**label(home), item=rid, name=row["title"],
                    unit=row.get("unitNumber"), match=score,
                    path=section + "/" + code + "/" + rid + "/")
        if via == "alias":
            item["matchedBy"] = "alias"
        if kind_hint:
            item["matchedBy"] = kind_hint
        if code != b["id"]:
            item["sharedFromOtherEdition"] = True
        out.append(item)
    return out


def dedupe_rows(rows):
    seen = set()
    out = []
    for row in rows:
        key = row["path"]
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def verify_pages(rows):
    """Check links in parallel and return the rows with url added."""
    if not rows:
        return []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(3, len(rows))) as pool:
        futures = [pool.submit(get, row["path"], True) for row in rows]
        for row, future in zip(rows, futures):
            row["url"] = future.result()
            row.pop("path", None)
    return rows


def fetch_index_payload(a, base):
    catalog = get("data/index.json")
    index = {ident(b["id"]): b for b in catalog.get("books", [])}
    books = [b for b in index.values() if
             (not a.book or b["id"] == a.book) and
             (not a.subject or b.get("subject") == a.subject) and
             (not a.grade or b.get("grade") == a.grade) and
             (not a.term or b.get("semester") == a.term) and
             (not a.system or (b.get("schoolSystem") or "6-3") == a.system) and
             (a.book or a.legacy or not b.get("supersededBy"))]
    base.update(catalogDate=catalog.get("generatedAt"),
                candidates=[label(b) for b in books][:12], bookCount=len(books))
    return index, books


def load_title_index():
    data = load_json_asset("title_index.json", None)
    if not isinstance(data, dict) or not isinstance(data.get("books"), dict) or not isinstance(data.get("items"), dict):
        return None
    return data


def title_index_lookup(a, ti, terms):
    """Shortlist rows across all books using the shipped index. No network."""
    books = ti["books"]
    eligible = {}
    for bid, meta in books.items():
        if a.book and bid != a.book:
            continue
        if a.subject and meta.get("subject") != a.subject:
            continue
        if a.grade and meta.get("grade") != a.grade:
            continue
        if a.term and meta.get("semester") != a.term:
            continue
        if a.system and meta.get("system") != a.system:
            continue
        if not (a.book or a.legacy or not meta.get("legacy")):
            continue
        eligible[bid] = meta
    if not eligible or a.kind not in ("lesson", "exam", "reading", "story"):
        return None

    if a.kind == "story":
        allowed_story_sources = {books[bid].get("storySource") for bid in eligible if books[bid].get("hasStories")}
        allowed_story_sources.discard(None)
    else:
        allowed_story_sources = set()

    scored = []
    for row in ti["items"].get(a.kind, []):
        try:
            bid, rid, title, unit, unit_title = row
        except Exception:
            continue
        if a.kind == "story":
            if bid not in allowed_story_sources:
                continue
        elif bid not in eligible:
            continue
        if a.unit is not None and unit != a.unit:
            continue
        score, via = score_row(terms, title, unit_title)
        if score:
            scored.append((score, bid, rid, title, unit, unit_title, via, None))

    if not scored:
        for row in ti["items"].get(a.kind, []):
            bid, rid, title, unit, unit_title = row
            if a.kind == "story":
                if bid not in allowed_story_sources:
                    continue
            elif bid not in eligible:
                continue
            if a.unit is not None and unit != a.unit:
                continue
            score = fuzzy_row(terms, title, unit_title)
            if score:
                scored.append((score, bid, rid, title, unit, unit_title, None, "fuzzy"))

    if not scored:
        return []
    best = max(item[0] for item in scored)
    best_rows = [item for item in scored if item[0] == best]
    seen = set()
    rows = []
    for score, bid, rid, title, unit, unit_title, via, hint in best_rows:
        key = (bid, rid)
        if key in seen:
            continue
        seen.add(key)
        meta = books.get(bid, {})
        item = dict(book=bid, title=meta.get("title") or bid, system=meta.get("system") or "6-3",
                    legacy=bool(meta.get("legacy")), item=rid, name=title, unit=unit, match=score,
                    path=SECTION[a.kind] + "/" + bid + "/" + rid + "/", kind=a.kind)
        if via == "alias":
            item["matchedBy"] = "alias"
        if hint:
            item["matchedBy"] = hint
        home_target = bid
        if a.kind == "story" and a.book and a.book != bid:
            item["sharedFromOtherEdition"] = True
        rows.append((score, home_target, item))
    rows.sort(key=lambda item: (-item[0], item[1], item[2]["item"]))

    # Verify shortlisted rows against live files; drop stale index entries.
    by_book = {}
    for score, bid, item in rows:
        by_book.setdefault(bid, []).append((score, bid, item))
    live = {}
    failed = False
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(by_book))) as pool:
        def fetch_one(bid):
            meta = books[bid]
            home_id = meta.get("storySource") if a.kind == "story" else bid
            code = ident(home_id or bid)
            leaf = "outline.json" if a.kind in ("lesson", "exam") else LEAF[a.kind]
            obj = get("data/books/" + code + "/" + leaf)
            ids = {}
            if a.kind == "exam":
                for u in obj.get("units", []):
                    if u.get("examLessonId"):
                        ids[u["examLessonId"]] = u.get("title", "")
            elif a.kind == "lesson":
                for r in obj.get("lessons", []):
                    ids[r["id"]] = r.get("title", "")
            elif a.kind == "reading":
                for r in obj.get("passages", []):
                    ids[r["id"]] = r.get("title", "")
            else:
                for r in obj.get("stories", []):
                    ids[r["id"]] = r.get("title", "")
            return bid, ids
        futures = {pool.submit(fetch_one, bid): bid for bid in by_book}
        for future in concurrent.futures.as_completed(futures):
            bid = futures[future]
            try:
                _, ids = future.result()
                live[bid] = ids
            except Exception:
                failed = True
    if failed and not live:
        raise OSError("live verification unavailable")

    verified = []
    for score, bid, item in rows:
        ids = live.get(bid)
        if not ids or item["item"] not in ids:
            continue
        verified.append(item)
    return verified


def run_title_index(a, ti, terms, base):
    rows = title_index_lookup(a, ti, terms)
    if rows is None:
        return None
    if not rows:
        out = dict(base, status="no_match")
        out.pop("matches", None)
        return out
    best_score = rows[0]["match"]
    rows = [r for r in rows if r["match"] == best_score]
    matched_books = {r["book"] for r in rows}
    labels = []
    for bid in sorted(matched_books):
        meta = ti["books"].get(bid, {})
        labels.append(dict(book=bid, title=meta.get("title") or bid,
                           system=meta.get("system") or "6-3", legacy=bool(meta.get("legacy"))))
    base = dict(base, candidates=labels[:12], bookCount=len(labels))
    if len(matched_books) > 1:
        return dict(base, status="clarify", editions=sorted(matched_books))
    try:
        verified = verify_pages(rows[:3])
    except Exception:
        return dict(base, status="unavailable")
    if not verified:
        return dict(base, status="no_match")
    return dict(base, status="ok" if len(verified) == 1 else "choices",
                matchCount=len(verified), matches=verified)


def run(a):
    base = {}
    index, books = fetch_index_payload(a, base)
    if not books:
        return dict(base, status="no_book")
    aliases = load_aliases()
    terms = expand_terms(a.topic, aliases) if a.topic else []

    # No or too many candidate books: use the local title index when a topic exists.
    if terms and len(books) > 6 and a.kind != "book":
        ti = load_title_index()
        if ti is not None:
            result = run_title_index(a, ti, terms, base)
            if result is not None:
                return result
        return dict(base, status="clarify")

    if len(books) > 6 or (len(books) > 1 and not terms):
        return dict(base, status="clarify")
    if a.kind == "book":
        if len(books) != 1:
            return dict(base, status="clarify")
        return dict(base, status="ok", url=get("book/" + books[0]["id"] + "/", True))

    all_rows, failed = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [(b, pool.submit(entries, b, a, index, terms)) for b in books]
        for b, job in jobs:
            try:
                all_rows.extend(job.result())
            except Exception:
                failed.append(b["id"])
    if failed:
        return dict(base, status="unavailable", failed=failed)
    if not all_rows:
        # A single-book or few-book query may still be a typo: try the global index once.
        if terms and len(books) > 1:
            ti = load_title_index()
            if ti is not None:
                result = run_title_index(a, ti, terms, base)
                if result is not None and result.get("status") != "no_match":
                    return result
        return dict(base, status="no_match")

    best = max(row["match"] for row in all_rows)
    rows = dedupe_rows([row for row in all_rows if row["match"] == best])
    result = dict(base, matchCount=len(rows))
    if len({row["book"] for row in rows}) > 1:
        return dict(result, status="clarify", editions=sorted({row["book"] for row in rows}))
    try:
        preview = verify_pages(rows[:3])
    except Exception:
        return dict(result, status="unavailable")
    if not preview:
        return dict(result, status="no_match")
    return dict(result, status="ok" if len(preview) == 1 else "choices",
                matchCount=len(rows), matches=preview)


def main():
    global DEADLINE
    DEADLINE = time.monotonic() + BUDGET
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=["lesson", "reading", "story", "exam", "book"], default="lesson")
    parser.add_argument("--grade", type=int, choices=range(1, 7))
    parser.add_argument("--subject", choices=["math", "chinese", "english", "science"])
    parser.add_argument("--term", choices=["up", "down"])
    parser.add_argument("--system", choices=["5-4", "6-3"])
    parser.add_argument("--legacy", action="store_true", help="include old editions")
    parser.add_argument("--book")
    parser.add_argument("--unit", type=int)
    parser.add_argument("--topic")
    args = parser.parse_args()
    try:
        payload = run(args)
    except Exception:
        payload = {"status": "unavailable", "reason": "network or timeout"}
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
