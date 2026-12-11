"""Synchronize approved pronunciation URLs without changing learning data."""
import argparse
import csv
from pathlib import Path

from sqlalchemy import select
from server.db.database import SessionLocal
from server.models import Glossary

ROOT = Path(__file__).resolve().parents[2]


def sync(db, manifest: Path, audio_root: Path, apply: bool = False):
    with manifest.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    terms = {t.term_id: t for t in db.scalars(select(Glossary)).all()}
    seen = set()
    updates = []
    for r in rows:
        tid = int(r["term_id"])
        kind = r["kind"]
        if tid <= 0 or kind not in ("term", "full_name"):
            raise ValueError(f"Invalid audio entry: {r}")
        key = (tid, kind)
        path = f"{kind}/{tid:04d}.mp3"
        if key in seen or r["audio_path"] != path:
            raise ValueError(f"Duplicate or invalid path: {path}")
        seen.add(key)
        file = audio_root / path
        if not file.is_file() or file.stat().st_size == 0:
            raise ValueError(f"Missing or empty audio: {file}")
        term = terms.get(tid)
        expected = getattr(term, kind, None)
        if term is None or expected != r["display_text"]:
            raise ValueError(f"Glossary mismatch: {tid} {kind}")
        field = "pronunciation_audio" if kind == "term" else "full_name_pronunciation_audio"
        updates.append((term, field, "/static/audio/" + path))
    if {tid for tid, kind in seen if kind == "term"} != set(terms):
        raise ValueError("Manifest term coverage differs from database")
    changed = sum(getattr(term, field) != url for term, field, url in updates)
    if apply:
        try:
            for term, field, url in updates:
                setattr(term, field, url)
            db.commit()
        except Exception:
            db.rollback()
            raise
    print(f"{'APPLIED' if apply else 'DRY RUN'}: {len(updates)} audio paths, {changed} changes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "data/audio_manifest.csv")
    parser.add_argument("--audio-root", type=Path, default=ROOT / "server/static/audio")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with SessionLocal() as db:
        sync(db, args.manifest, args.audio_root, args.apply)


if __name__ == "__main__":
    main()
