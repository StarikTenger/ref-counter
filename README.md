# ref-counter

A tiny CLI for storing numbered URL references so the numbers stay stable and can be written on paper.

## Quick usage

```bash
# Add a reference
ref add https://example.com "paper about topic"
# or shorthand (comment can be unquoted)
ref https://example.com paper about topic
# prints: 1

# Get URL by number
ref get 1

# Open URL in browser
ref open 1

# Show all references
ref display

# Edit an entry
ref edit 1 -c "updated comment"
ref ed 1 -c "updated comment"
ref edit 1 -u https://example.org

# Delete the last entry only
ref remove-last

# Delete the last 3 entries
ref remove-last 3

# Create a backup
ref backup create

# Restore the newest backup
ref backup restore latest

# Show config and data paths
ref paths

# Print bash autocomplete script
ref completion bash
```

## Installation

`pipx` installs the app into an isolated environment and exposes the `ref` command globally for your user.

```bash
# Ubuntu/Debian
sudo apt install pipx

# from this project directory
pipx install .

pipx ensurepath
```

For development (live code changes), install in editable mode:

```bash
pipx install --editable .
```

After installation:

```bash
ref --help
```

## Commands

### Core commands

- `ref add URL [COMMENT]` — add a new reference and print its number.
- `ref URL [COMMENT ...]` — shorthand for `add`.
- `ref get NUMBER` — print the URL for a number.
- `ref open NUMBER` — open the URL in the default browser.
- `ref display` — print all references.
- `ref edit NUMBER [-u URL] [-c COMMENT]` — update URL and/or comment.
- `ref remove-last [N]` — delete only trailing entries.
- `ref flush` — remove all entries after confirmation.
- `ref html` — generate an HTML view and open it in the browser.

### Backup commands

- `ref backup create [NAME]` — create a backup. If `NAME` is omitted, a timestamp name is used.
- `ref backup list` — list available backups.
- `ref backup restore NAME` — restore a specific backup.
- `ref backup restore latest` — restore the newest backup.

Before destructive operations, the app creates automatic backups when needed.

### Config commands

- `ref config show` — show full config.
- `ref config get KEY` — print one config value.
- `ref config set KEY VALUE` — update config value.
- `ref config reset` — reset config to defaults.
- `ref config --path DIR` — set the data directory.
- `ref config set paths.html_dir DIR` — set where `ref html` writes `refs.html`.
- `ref config paths` — show resolved config/data/backup paths.
- `ref paths` — shortcut to show resolved paths.

### Cleanup commands

- `ref cleanup` — remove generated files such as HTML output.
- `ref cleanup --all` — remove all app-related folders.
- `ref cleanup --all --yes` — skip interactive confirmation.

## Prefix commands (aliases by unique prefix)

You can type any command using a unique prefix:

- `ref e ...` / `ref ed ...` / `ref edi ...` → `ref edit ...`
- `ref back l` → `ref backup list`
- `ref conf sh` → `ref config show`

If a prefix is ambiguous, the app prints an error and possible matches.
Example: `ref c` is ambiguous between `config`, `cleanup`, and `completion`.

## Autocomplete

Bash completion is available:

```bash
ref completion bash > ~/.local/share/ref-counter/ref-completion.bash
source ~/.local/share/ref-counter/ref-completion.bash
```

To load it automatically, source that file from your shell startup file.

## How numbering works

Numbers of existing references never change.
If you delete only trailing entries, those deleted tail numbers may be reused.

Example:

- add first URL → `1`
- add second URL → `2`
- delete last entry (`2`)
- add another URL → `2`

This keeps existing references stable while allowing rollback of deleted tail IDs.

## Storage locations

Default Linux paths:

- Config: `~/.config/ref-counter/config.json`
- Data: `~/.local/share/ref-counter/refs.csv`
- Backups: `~/.local/share/ref-counter/backups/`
- HTML output: `~/Downloads/refs.html` (configurable via `paths.html_dir`)

To see active paths on your machine:

```bash
ref paths
```

## CSV format

The main database file is a CSV with this header:

```text
id,url,comment,created_at,updated_at
```

If the header does not match, the app stops and prints an error instead of guessing.

## Confirmations

Some destructive actions ask for confirmation by default:

- `flush`
- `backup restore`
- `remove-last`
- `cleanup --all`

You can configure them through config values:

```bash
ref config set confirm.delete_last false
ref config set confirm.flush true
```

## Notes

- URL format is not validated.
- Comment may be empty.
- The app uses only the Python standard library.
- Exit codes:
  - `0` success
  - `1` runtime error
  - `2` invalid usage or validation error
