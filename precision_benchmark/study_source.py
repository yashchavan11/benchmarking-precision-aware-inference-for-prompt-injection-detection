"""Part 1 package identities across Git checkouts and execution environments."""
from hashlib import sha256
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
SCHEME = "sha256-python-source-crlf-to-lf-v1"


def canonical_sha256(path):
    """Ignore Git's CRLF conversion only. Preserve all other source bytes."""
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def sources(directory=PACKAGE):
    return {path.name: canonical_sha256(path) for path in sorted(directory.glob("*.py"))}


def raw_sources(directory=PACKAGE):
    """Exact bytes on the worker, for forensic comparison with the portable identity."""
    return {path.name: sha256(path.read_bytes()).hexdigest() for path in sorted(directory.glob("*.py"))}


def check_raw_sources(recorded, directory=PACKAGE):
    """Validate execution bytes against this revision across ordinary Git newline conversions."""
    paths = sorted(directory.glob("*.py"))
    if not isinstance(recorded, dict) or recorded.keys() != {p.name for p in paths}:
        raise ValueError("Incomplete executed-source inventory")
    for path in paths:
        actual = path.read_bytes()
        lf = actual.replace(b"\r\n", b"\n")
        variants = (actual, lf, lf.replace(b"\n", b"\r\n"))
        if all(sha256(raw).hexdigest() != recorded[path.name] for raw in variants):
            raise ValueError(f"Executed source differs from the study snapshot: {path.name}")
