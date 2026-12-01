"""Restore the published text-free Part 1 evidence onto the analysis output volume."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import tarfile
import tempfile


EVIDENCE = Path(__file__).resolve().parents[1] / "docs" / "evidence"
STUDY_RECEIPTS = (
    "part1-20261130/validation.json",
    "part1-20261130/profiling.json",
    "part1-20261201/release.json",
    "part1-20261201/test-a-receipt.json",
)


def checked_bytes(path, entry):
    data = path.read_bytes()
    if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError(f"Published evidence differs from its receipt: {path.name}")
    return data


def member_path(name):
    path = PurePosixPath(name)
    if (path.as_posix() != name or not path.parts or path.is_absolute()
            or ".." in path.parts or "\\" in name or ":" in name
            or any(part.endswith((" ", ".")) or PureWindowsPath(part).is_reserved()
                   for part in path.parts)):
        raise ValueError(f"Invalid evidence member path: {name!r}")
    return path


def restore_study(destination):
    for relative in STUDY_RECEIPTS:
        receipt = EVIDENCE / relative
        entry = json.loads(receipt.read_bytes())["archive"]
        data = checked_bytes(receipt.parent / member_path(entry["path"]), entry)
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
            for member in archive:
                target = destination / member_path(member.name)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.extractfile(member) as source, target.open("xb") as output:
                        shutil.copyfileobj(source, output)
                else:
                    raise ValueError(f"Unexpected archive member type: {member.name}")
    return Path("study/test-a/comparison/comparison.json")


def restore_pilot(destination):
    source = EVIDENCE / "p1b-pilot-20261117"
    inventory = (source / "inventory.json").read_bytes()
    for name, entry in json.loads(inventory)["members"].items():
        relative = member_path(name)
        data = checked_bytes(source / relative, entry)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
    with (destination / "inventory.json").open("xb") as stream:
        stream.write(inventory)
    return Path("comparison.json")


def stage(bundle, workspace):
    workspace.mkdir(parents=True, exist_ok=False)
    restored = workspace / "evidence"
    with tempfile.TemporaryDirectory(dir=workspace) as scratch:
        pending = Path(scratch) / "evidence"
        pending.mkdir()
        restore = {"test-a": restore_study, "pilot": restore_pilot}[bundle]
        comparison = restore(pending)
        if not (pending / comparison).is_file():
            raise ValueError("The restored bundle is missing its comparison manifest")
        pending.rename(restored)
    return restored / comparison


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", choices=("test-a", "pilot"), required=True)
    parser.add_argument("--output", type=Path, required=True,
                        help="New workspace on the intended output volume. Evidence is restored under evidence/.")
    args = parser.parse_args()
    try:
        manifest = stage(args.bundle, args.output)
    except (OSError, ValueError, KeyError, tarfile.TarError) as exc:
        parser.exit(1, f"Could not stage {args.bundle} evidence: {exc}\n")
    print(f"Verified comparison manifest: {manifest}")


if __name__ == "__main__":
    main()
