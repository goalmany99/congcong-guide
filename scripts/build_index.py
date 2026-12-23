"""Build the lightweight title index shipped with the skill.

Reads public Congcong catalogue files and writes references/title_index.json.
Standard library only. Run again when the catalogue changes.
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
TIMEOUT = 10
DEFAULT_OUT = Path(__file__).resolve().parent.parent / "references" / "title_index.json"


class StayHere(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get_json(path):
    request = urllib.request.Request(ROOT + path, headers={"Accept": "application/json"})
    with urllib.request.build_opener(StayHere()).open(request, timeout=TIMEOUT) as resp:
        if resp.status != 200:
            raise ValueError("bad status: " + path)
        raw = resp.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("response too large: " + path)
        return json.loads(raw.decode("utf-8"))


def ident(value):
    if not isinstance(value, str) or not value or len(value) > 120:
        raise ValueError("bad identifier")
    if any(not (c.isalnum() or c in "-_") for c in value):
        raise ValueError("bad identifier")
    return value


def sort_key(title):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", title or "").lower())


def fetch_book(book):
    """Return (outline, passages, stories) for one book; missing optional files are None."""
    bid = book["id"]
    outline = get_json("data/books/" + bid + "/outline.json")
    passages = None
    if book.get("hasPassages"):
        passages = get_json("data/books/" + bid + "/passages.json")
    return bid, outline, passages


def fetch_stories(source_id):
    return source_id, get_json("data/books/" + source_id + "/stories.json")


def build():
    catalog = get_json("data/index.json")
    catalog_books = catalog["books"]
    books = {}
    for b in catalog_books:
        bid = ident(b["id"])
        books[bid] = {
            "subject": b.get("subject"),
            "grade": b.get("grade"),
            "semester": b.get("semester"),
            "system": b.get("schoolSystem") or "6-3",
            "title": b.get("fullName") or bid,
            "publisher": b.get("publisherLabel") or "",
            "legacy": bool(b.get("supersededBy")),
            "hasPassages": bool(b.get("hasPassages")),
            "hasStories": bool(b.get("hasStories")),
            "storySource": b.get("storySourceId") or bid,
        }

    errors = []
    outlines = {}
    passages = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(fetch_book, b): b["id"] for b in catalog_books}
        for future in concurrent.futures.as_completed(futures):
            bid = futures[future]
            try:
                _, outline, passage_obj = future.result()
                outlines[bid] = outline
                if passage_obj is not None:
                    passages[bid] = passage_obj
            except Exception as exc:  # noqa: BLE001 - report which book failed
                errors.append({"book": bid, "stage": "outline", "error": str(exc)[:120]})

    story_sources = sorted({v["storySource"] for v in books.values() if v["hasStories"]})
    stories = {}
    story_errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch_stories, sid): sid for sid in story_sources}
        for future in concurrent.futures.as_completed(futures):
            sid = futures[future]
            try:
                _, obj = future.result()
                stories[sid] = obj
            except Exception as exc:  # noqa: BLE001
                story_errors.append({"book": sid, "stage": "stories", "error": str(exc)[:120]})
                errors.append({"book": sid, "stage": "stories", "error": str(exc)[:120]})

    items = {"lesson": [], "exam": [], "reading": [], "story": []}
    for bid, outline in sorted(outlines.items()):
        if outline.get("bookId") != bid:
            errors.append({"book": bid, "stage": "outline", "error": "bookId mismatch"})
            continue
        for row in outline.get("lessons", []):
            items["lesson"].append([
                bid, ident(row["id"]), row.get("title", ""),
                row.get("unitNumber"), row.get("unitTitle", ""),
            ])
        for unit in outline.get("units", []):
            exam_id = unit.get("examLessonId")
            if exam_id:
                items["exam"].append([
                    bid, ident(exam_id), unit.get("title", ""),
                    unit.get("unit_number"), unit.get("title", ""),
                ])

    for bid, obj in sorted(passages.items()):
        if obj.get("bookId") != bid:
            errors.append({"book": bid, "stage": "passages", "error": "bookId mismatch"})
            continue
        for row in obj.get("passages", []):
            items["reading"].append([
                bid, ident(row["id"]), row.get("title", ""),
                row.get("unitNumber"), "",
            ])

    for sid, obj in sorted(stories.items()):
        for row in obj.get("stories", []):
            items["story"].append([
                sid, ident(row["id"]), row.get("title", ""),
                row.get("unitNumber"), row.get("unitTitle", ""),
            ])

    for kind in items:
        items[kind].sort(key=lambda row: (row[0], sort_key(row[2]), row[1]))

    payload = {
        "schema": "congcong-title-index",
        "version": 1,
        "catalogDate": catalog.get("generatedAt"),
        "builtAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "counts": {kind: len(rows) for kind, rows in items.items()},
        "books": books,
        "items": items,
    }
    if errors:
        payload["errors"] = errors
    return payload


def main():
    parser = argparse.ArgumentParser(description="Build the local title index.")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--check", action="store_true", help="compare catalog date only, do not write")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    out = Path(args.out)
    if args.check:
        if not out.exists():
            print(json.dumps({"status": "missing"}, ensure_ascii=False))
            return 1
        current = json.loads(out.read_text(encoding="utf-8"))
        latest = get_json("data/index.json").get("generatedAt")
        print(json.dumps({
            "status": "current" if current.get("catalogDate") == latest else "stale",
            "indexCatalogDate": current.get("catalogDate"),
            "onlineCatalogDate": latest,
        }, ensure_ascii=False))
        return 0 if current.get("catalogDate") == latest else 2

    payload = build()
    if payload.get("errors"):
        print(json.dumps({"status": "failed", "errors": payload["errors"]}, ensure_ascii=False))
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix(out.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(out)
    print(json.dumps({
        "status": "ok",
        "out": str(out),
        "bytes": out.stat().st_size,
        "catalogDate": payload["catalogDate"],
        "counts": payload["counts"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps({"status": "unavailable", "error": str(exc)[:120]}, ensure_ascii=False))
        sys.exit(1)
