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

## Limits

- Run manually on a quiet folder you own. This is a point-in-time comparison. Files can change during a scan.
- Keep the baseline outside the scanned folder. Save refuses to overwrite an existing file. Protect snapshots because they contain filenames and hashes.
- The scanner skips symbolic links and directory junctions. It compares regular file contents and paths only. It cannot tell who made an edit or whether it was malicious.
- Exit codes are 0 for saved or unchanged, 1 for differences and 2 for input or file errors.

Run the six tests with `py -3.12 -m unittest -v`. They use temporary folders.
