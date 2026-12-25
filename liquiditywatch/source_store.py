"""Immutable, content-addressed storage for retrieved source files.

Source payloads live at ``raw/<source>/<sha256>`` during a collection run.
Writes go to a temporary sibling and are renamed into place, so a crashed
run can never leave a truncated file at the hash path; an existing file is
reused only after its hash is re-verified.
"""
import hashlib
import os
from pathlib import Path
import tempfile


def store_immutable(path, payload, digest=None):
    path = Path(path)
    digest = digest or hashlib.sha256(payload).hexdigest()
    if hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("Source payload does not match its declared SHA-256")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Immutable source file corrupt at {path}; refusing reuse")
        return path
    fd, temp_name = tempfile.mkstemp(prefix=".incoming-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if path.exists():  # another writer won; verify rather than overwrite
            os.unlink(temp_name)
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Immutable source file corrupt at {path}; refusing reuse")
        else:
            os.rename(temp_name, path)
    except BaseException:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise
    return path
