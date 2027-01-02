# FileWatch Lite

Compare a folder with an earlier snapshot. This Python 3.12 command-line app uses the standard library, reads files in chunks and sends nothing over the network.

## Try it on Windows

From a fresh copy of this repository, open PowerShell and run the following demo.

```powershell
mkdir demo
"one" | Set-Content demo/notes.txt
py -3.12 filewatch.py save demo snapshot.json
"two" | Set-Content demo/notes.txt
py -3.12 filewatch.py check demo snapshot.json
```

Expected result

```text
CHANGED 'notes.txt'
```

The text changed but its length stayed the same. Comparing SHA-256 hashes detects that edit. A renamed file appears as a NEW path and a MISSING path.

## Show unchanged files

The normal `check` mode prints only differences. Add `--show-unchanged` when you also want every matching path in the report:

```powershell
py -3.12 filewatch.py check demo snapshot.json --show-unchanged
```

This prints `UNCHANGED` for matching hashes while keeping the exit code unchanged: `0` means no differences, `1` means at least one difference and `2` means invalid input or a file error. The default report remains compact for existing scripts.

## JSON reports for automation

Use `--json` when another script needs a stable report instead of human-readable lines:

```powershell
py -3.12 filewatch.py check demo snapshot.json --show-unchanged --json
```

The command prints a JSON array such as `[{"status":"UNCHANGED","path":"notes.txt"}]`. It still uses the same exit codes, so an automation can parse the report and use the exit status independently. `save` also emits `{"status":"SAVED"}` with this flag.

## Duplicate paths

Each path must appear once in the snapshot. If two entries for `notes.txt` disagree, Python’s default JSON decoder keeps the last one. A matching last entry could hide a change. FileWatch checks the decoded names first and rejects repeats, even when the hashes agree.

Try this in PowerShell after the demo above. It creates a separate example in memory and writes it to a new file beside the demo folder.

```powershell
$a = "a" * 64
$b = "b" * 64
$sample = '{"notes.txt":"' + $a + '","notes.txt":"' + $b + '"}'
New-Item -Path duplicate.json -ItemType File -Value $sample
py -3.12 filewatch.py check demo duplicate.json
$LASTEXITCODE
```

On a fresh run, expect `Error: 'Invalid snapshot: duplicate path.'` and exit code `2`. Use a trusted backup of the snapshot to check the folder. Saving a new snapshot now would record the current files and lose the comparison with the original state.

## Snapshot size and format checks

FileWatch accepts regular UTF-8 JSON snapshot files up to 8 MiB (8,388,608 bytes), including whitespace. It reads at most one byte beyond that limit before rejecting an oversized snapshot. Invalid UTF-8, malformed JSON and deeply nested JSON return exit code `2` instead of a traceback. An oversized save is rejected before creating the snapshot, so the app cannot write one it would refuse to read.

For example, to test the limit without using real files, run this in PowerShell alongside the earlier demo:

```powershell
py -3.12 -c "from pathlib import Path; p=Path('oversized-demo.json'); f=p.open('xb'); f.write(b' ' * (8*1024*1024+1)); f.close()"
py -3.12 filewatch.py check demo oversized-demo.json
$LASTEXITCODE
```

Expect exit code `2` and a size limit error. The example creates a separate synthetic file and refuses to overwrite an existing one. If a legitimate snapshot is too large, scan smaller folders and keep separate baselines.

## Limits

- Run manually on a quiet folder you own. This is a point-in-time comparison. Files can change during a scan.
- Keep the baseline outside the scanned folder. Save refuses to overwrite an existing file. Protect snapshots because they contain filenames and hashes.
- The 8 MiB limit bounds snapshot input, not the entire process memory. The folder inventory and report still grow with the number of files; this is not a sandbox or a hard RAM cap.
- The scanner skips symbolic links and directory junctions. It compares regular file contents and paths only. It cannot tell who made an edit or whether it was malicious.
- Exit codes are 0 for saved or unchanged, 1 for differences and 2 for input or file errors.

## Tests

Run `py -3.12 -m unittest -v` in the repository folder. The twenty tests use temporary folders, including exact byte boundaries, oversize rejection before scanning or saving, a directory, invalid UTF-8 and deeply nested JSON. Two cover repeated paths, including a second spelling that uses a JSON escape. The check compares decoded names exactly. It does not merge case variants or detect a valid hash that someone replaced.

[Try the browser demo](https://alvinsaju9-hub.github.io/#filewatch-demo) to compare sample inventories without installing Python. The demo uses short labels for hashes. The command line app reads and validates real snapshot files.
