"""Compare a local directory with a saved SHA-256 inventory."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


MAX_SNAPSHOT_BYTES = 8 * 1024 * 1024


def scan(root):
    files = {}

    def fail(error):
        raise error

    for folder, dirs, names in root.walk(on_error=fail):
        dirs[:] = [d for d in dirs if not (folder / d).is_junction()
                   and not (folder / d).is_symlink()]
        for name in names:
            path = folder / name
            if path.is_symlink() or not path.is_file():
                continue
            with path.open("rb") as stream:
                files[path.relative_to(root).as_posix()] = hashlib.file_digest(
                    stream, "sha256").hexdigest()
    return files


def compare(old, new, include_unchanged=False):
    """Yield path results, optionally including files whose hash stayed equal."""
    for path in sorted(old.keys() | new.keys()):
        if path not in old:
            yield "NEW", path
        elif path not in new:
            yield "MISSING", path
        elif old[path] != new[path]:
            yield "CHANGED", path
        elif include_unchanged:
            yield "UNCHANGED", path


def _unique_paths(pairs):
    """Check decoded JSON names before a dict can discard repeated entries."""
    inventory = {}
    for path, digest in pairs:
        if path in inventory:
            raise ValueError("Invalid snapshot: duplicate path.")
        inventory[path] = digest
    return inventory


def load_snapshot(baseline):
    """Read a bounded UTF-8 JSON inventory before scanning the folder."""
    if not baseline.is_file():
        raise ValueError("Snapshot must be a regular file.")
    with baseline.open("rb") as stream:
        raw = stream.read(MAX_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("Snapshot exceeds the 8 MiB size limit.")
    try:
        old = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_paths)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError("Invalid snapshot: expected a flat UTF-8 JSON object.") from error
    if not isinstance(old, dict) or not all(
        isinstance(v, str) and len(v) == 64 and set(v) <= set("0123456789abcdef")
        for v in old.values()
    ):
        raise ValueError("Invalid snapshot.")
    return old


def run(mode, folder, baseline, show_unchanged=False, json_output=False):
    root = folder.resolve(strict=True)
    if not root.is_dir() or baseline.resolve().is_relative_to(root):
        raise ValueError("Choose a folder and a baseline outside it.")
    if mode == "save":
        data = json.dumps(scan(root), sort_keys=True, indent=2).encode("utf-8")
        if len(data) > MAX_SNAPSHOT_BYTES:
            raise ValueError("Snapshot exceeds the 8 MiB size limit; scan a smaller folder.")
        # Binary output keeps the byte count identical on Windows and Linux.
        with baseline.open("xb") as stream:
            stream.write(data)
        if json_output:
            print(json.dumps({"status": "SAVED"}))
        else:
            print("Snapshot saved.")
        return 0
    old = load_snapshot(baseline)
    results = list(compare(old, scan(root), include_unchanged=show_unchanged))
    if json_output:
        print(json.dumps(
            [{"status": label, "path": path} for label, path in results],
            ensure_ascii=True,
        ))
    else:
        for label, path in results:
            print(label, ascii(path))
        if not results:
            print("No changes.")
    changed = [item for item in results if item[0] != "UNCHANGED"]
    return int(bool(changed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["save", "check"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument(
        "--show-unchanged", action="store_true",
        help="include files whose content hash did not change",
    )
    parser.add_argument(
        "--json", action="store_true", dest="json_output",
        help="emit a machine-readable JSON report",
    )
    args = parser.parse_args()
    try:
        return run(
            args.mode, args.folder, args.baseline,
            args.show_unchanged, args.json_output,
        )
    except (OSError, ValueError) as error:
        print("Error:", ascii(str(error)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
