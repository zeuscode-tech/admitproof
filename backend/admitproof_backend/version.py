"""Implementation fingerprint for local measured reports, independent of file mtimes."""
import hashlib
from pathlib import Path

def implementation_sha256():
    root=Path(__file__).resolve().parent
    h=hashlib.sha256()
    for p in sorted(root.glob("*.py")):
        h.update(p.name.encode()+b"\0");h.update(p.read_bytes()+b"\0")
    return h.hexdigest()
