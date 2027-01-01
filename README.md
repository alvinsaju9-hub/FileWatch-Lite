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

## Limits

- Run manually on a quiet folder you own. This is a point-in-time comparison. Files can change during a scan.
- Keep the baseline outside the scanned folder. Save refuses to overwrite an existing file. Protect snapshots because they contain filenames and hashes.
- The scanner skips symbolic links and directory junctions. It compares regular file contents and paths only. It cannot tell who made an edit or whether it was malicious.
- Exit codes are 0 for saved or unchanged, 1 for differences and 2 for input or file errors.

## Tests

Run `py -3.12 -m unittest -v` in the repository folder. The thirteen tests use temporary folders. Two cover repeated paths, including a second spelling that uses a JSON escape. The check compares decoded names exactly. It does not merge case variants or detect a valid hash that someone replaced.

[Try the browser demo](https://alvinsaju9-hub.github.io/#filewatch-demo) to compare sample inventories without installing Python. The demo uses short labels for hashes. The command line app reads and validates real snapshot files.
