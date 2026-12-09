"""SQLite state: listings, outreach status and API caches."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
  id TEXT PRIMARY KEY,
  data TEXT NOT NULL,
  first_seen TEXT NOT NULL,
  last_seen TEXT NOT NULL,
  score REAL,
  status TEXT NOT NULL DEFAULT 'new',
  note TEXT
);
CREATE TABLE IF NOT EXISTS cache (
  kind TEXT NOT NULL,
  key TEXT NOT NULL,
  value TEXT,
  ts TEXT NOT NULL,
  PRIMARY KEY (kind, key)
);
"""

STATUSES = ("new", "drafted", "contacted", "replied", "viewing", "applied", "won", "rejected", "ignored")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path, timeout=60)  # wait for another process's write instead of failing
        self.db.executescript(SCHEMA)

    # listings
    def upsert(self, item: dict, seen: str | None = None) -> bool:
        """Insert or refresh a listing. Returns True if it is new. seen: when it was last seen, if not now."""
        row = self.db.execute("SELECT data, first_seen FROM listings WHERE id=?", (item["id"],)).fetchone()
        ts = seen or now()
        if row:
            old = json.loads(row[0])
            fresh = {k: v for k, v in item.items() if v not in (None, "", [])}
            if old.get("detail_done"):  # the listing page is more accurate than the search card
                fresh = {k: v for k, v in fresh.items() if k in ("title", "online", "posted_at", "url", "snippet")}
            merged = {**old, **fresh}
            self.db.execute("UPDATE listings SET data=?, last_seen=MAX(last_seen, ?) WHERE id=?",
                            (json.dumps(merged, ensure_ascii=False), ts, item["id"]))
            return False
        self.db.execute(
            "INSERT INTO listings (id, data, first_seen, last_seen) VALUES (?,?,?,?)",
            (item["id"], json.dumps(item, ensure_ascii=False), ts, ts),
        )
        return True

    def save(self, item: dict, score: float | None = None):
        self.db.execute("UPDATE listings SET data=?, score=? WHERE id=?", (json.dumps(item, ensure_ascii=False), score, item["id"]))

    def get(self, lid: str) -> dict | None:
        row = self.db.execute("SELECT data, first_seen, last_seen, score, status, note FROM listings WHERE id=?", (lid,)).fetchone()
        return self._row(row) if row else None

    def active(self, max_age_days: int = 4) -> list[dict]:
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=max_age_days)).isoformat(timespec="seconds")
        rows = self.db.execute(
            "SELECT data, first_seen, last_seen, score, status, note FROM listings WHERE last_seen >= ?", (cutoff,)
        ).fetchall()
        return [self._row(r) for r in rows]

    def set_status(self, lid: str, status: str, note: str | None = None):
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        cur = self.db.execute("UPDATE listings SET status=?, note=COALESCE(?, note) WHERE id=?", (status, note, lid))
        if cur.rowcount == 0:
            raise KeyError(lid)
        self.commit()

    def by_status(self, statuses: tuple[str, ...]) -> list[dict]:
        q = ",".join("?" * len(statuses))
        rows = self.db.execute(
            f"SELECT data, first_seen, last_seen, score, status, note FROM listings WHERE status IN ({q})", statuses
        ).fetchall()
        return [self._row(r) for r in rows]

    @staticmethod
    def _row(r) -> dict:
        d = json.loads(r[0])
        d.update(first_seen=r[1], last_seen=r[2], score=r[3], status=r[4], note=r[5])
        return d

    # cache
    def cache_get(self, kind: str, key: str):
        row = self.db.execute("SELECT value FROM cache WHERE kind=? AND key=?", (kind, key)).fetchone()
        return json.loads(row[0]) if row else None

    def cache_has(self, kind: str, key: str) -> bool:
        return self.db.execute("SELECT 1 FROM cache WHERE kind=? AND key=?", (kind, key)).fetchone() is not None

    def cache_put(self, kind: str, key: str, value):
        self.db.execute(
            "INSERT OR REPLACE INTO cache (kind, key, value, ts) VALUES (?,?,?,?)",
            (kind, key, json.dumps(value, ensure_ascii=False), now()),
        )

    def commit(self):
        self.db.commit()

    # text export, so the state can live in a (private) git repo with small diffs
    def export_state(self, folder: Path, keep_days: int = 45, cache_days: int = 60) -> dict:
        """Write listings.jsonl and cache.jsonl, sorted, one record per line. Old untouched records are dropped."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        cut = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=keep_days)).isoformat(timespec="seconds")
        ccut = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=cache_days)).isoformat(timespec="seconds")
        n = c = 0
        with open(folder / "listings.jsonl", "w") as f:
            for lid, data, fs, ls, score, status, note in self.db.execute(
                    "SELECT id, data, first_seen, last_seen, score, status, note FROM listings ORDER BY id"):
                if ls < cut and status in ("new", "ignored", "rejected"):
                    continue
                f.write(json.dumps({"id": lid, "first_seen": fs, "last_seen": ls, "score": score, "status": status,
                                    "note": note, "data": json.loads(data)}, ensure_ascii=False, sort_keys=True) + "\n")
                n += 1
        with open(folder / "cache.jsonl", "w") as f:
            for kind, key, value, ts in self.db.execute("SELECT kind, key, value, ts FROM cache ORDER BY kind, key"):
                if ts < ccut:
                    continue
                f.write(json.dumps({"kind": kind, "key": key, "ts": ts, "value": json.loads(value) if value else None},
                                   ensure_ascii=False, sort_keys=True) + "\n")
                c += 1
        return {"listings": n, "cache": c}

    def import_state(self, folder: Path) -> dict:
        """Load listings.jsonl and cache.jsonl into this database (existing rows are replaced)."""
        folder = Path(folder)
        n = c = 0
        if (folder / "listings.jsonl").exists():
            for line in open(folder / "listings.jsonl"):
                r = json.loads(line)
                self.db.execute("INSERT OR REPLACE INTO listings (id, data, first_seen, last_seen, score, status, note) VALUES (?,?,?,?,?,?,?)",
                                (r["id"], json.dumps(r["data"], ensure_ascii=False), r["first_seen"], r["last_seen"], r["score"], r["status"], r["note"]))
                n += 1
        if (folder / "cache.jsonl").exists():
            for line in open(folder / "cache.jsonl"):
                r = json.loads(line)
                self.db.execute("INSERT OR REPLACE INTO cache (kind, key, value, ts) VALUES (?,?,?,?)",
                                (r["kind"], r["key"], json.dumps(r["value"], ensure_ascii=False), r["ts"]))
                c += 1
        self.db.commit()
        return {"listings": n, "cache": c}
