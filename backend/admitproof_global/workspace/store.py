"""Small SQLite workspace repository. No accounts, cookies, IPs or plaintext capabilities."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import time

RETENTION_SECONDS = 30 * 24 * 3600
MAX_WORKSPACES = 1024
MAX_BODY_BYTES = 96 * 1024


class Missing(Exception):
    pass


class Stale(Exception):
    pass


class Capacity(Exception):
    pass


def stamp(when=None):
    return datetime.fromtimestamp(time.time() if when is None else when, timezone.utc).isoformat(timespec="seconds")


def db_path():
    configured = os.environ.get("ADMITPROOF_WORKSPACE_DB")
    if configured:
        return Path(configured).expanduser()
    # Not inside static assets, a checkout, public cache or the shared catalog DB.
    return Path.home() / ".local" / "share" / "admitproof" / "workspace.sqlite3"


@contextmanager
def connection():
    path = db_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Runtime DB has owner-only permissions even with a permissive process umask.
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    os.close(fd)
    db = sqlite3.connect(path, timeout=5, isolation_level=None)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS applicant_workspace_v1(
                   capability_digest TEXT PRIMARY KEY, revision INTEGER NOT NULL,
                   updated INTEGER NOT NULL, payload TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS applicant_workspace_v1_updated ON applicant_workspace_v1(updated)")
        # Opportunistic local maintenance; unreadable immediately on expiry even
        # before cleanup. No background service or paid storage is required.
        cutoff = int(time.time()) - RETENTION_SECONDS
        if db.execute("SELECT 1 FROM applicant_workspace_v1 WHERE updated <= ? LIMIT 1", (cutoff,)).fetchone():
            db.execute("DELETE FROM applicant_workspace_v1 WHERE updated <= ?", (cutoff,))
        yield db
    finally:
        db.close()


def _digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def _view(row):
    data = json.loads(row["payload"])
    # Internal trusted source metadata is not accepted as user input on update.
    data.pop("_snapshot_metadata", None)
    return {"revision": row["revision"], "updated_at": stamp(row["updated"]), **data}


def initial():
    return {"profile": {}, "saved": [], "applications": [], "notes": [], "research": []}


def create():
    now = int(time.time())
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT COUNT(*) FROM applicant_workspace_v1").fetchone()[0] >= MAX_WORKSPACES:
            raise Capacity
        token = secrets.token_urlsafe(32)
        payload = json.dumps(initial(), separators=(",", ":"))
        db.execute("INSERT INTO applicant_workspace_v1 VALUES (?,1,?,?)", (_digest(token), now, payload))
        db.commit()
    return token, {"revision": 1, "updated_at": stamp(now), **initial()}


def read(token, *, private=False):
    with connection() as db:
        row = db.execute("SELECT revision,updated,payload FROM applicant_workspace_v1 WHERE capability_digest=? AND updated>?",
                         (_digest(token), int(time.time()) - RETENTION_SECONDS)).fetchone()
    if row is None:
        raise Missing
    out = _view(row)
    if private:
        out["_snapshot_metadata"] = json.loads(row["payload"]).get("_snapshot_metadata", {})
    return out


def replace(token, revision, payload):
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if len(encoded.encode()) > MAX_BODY_BYTES:
        raise ValueError("Workspace size exceeded")
    now = int(time.time())
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        digest = _digest(token)
        changed = db.execute("""UPDATE applicant_workspace_v1 SET revision=revision+1,updated=?,payload=?
                            WHERE capability_digest=? AND revision=? AND updated>?""",
                             (now, encoded, digest, revision, now - RETENTION_SECONDS))
        if changed.rowcount != 1:
            active = db.execute("SELECT 1 FROM applicant_workspace_v1 WHERE capability_digest=? AND updated>?",
                                (digest, now - RETENTION_SECONDS)).fetchone()
            if active:
                raise Stale
            raise Missing
        db.commit()
    return _view({"revision": revision+1, "updated": now, "payload": encoded})


def delete(token, revision):
    now = int(time.time())
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        changed = db.execute("DELETE FROM applicant_workspace_v1 WHERE capability_digest=? AND revision=? AND updated>?",
                             (_digest(token), revision, now - RETENTION_SECONDS))
        if not changed.rowcount:
            active = db.execute("SELECT 1 FROM applicant_workspace_v1 WHERE capability_digest=? AND updated>?",
                                (_digest(token), now - RETENTION_SECONDS)).fetchone()
            if active:
                raise Stale
            raise Missing
        db.commit()
