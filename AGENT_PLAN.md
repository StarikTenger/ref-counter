# AGENT_PLAN.md

## Overview
This document outlines the plan to create a simple Python script for managing URLs. The script will allow users to add, retrieve, open, display, flush, and serialize URLs stored in a CSV file.

Important data rule: numbers for existing URL references must never change. If trailing entries are deleted, only those deleted tail numbers may be reused.

## Requested CLI UX Changes (March 2026)
This section captures newly requested behavior updates:

1. **Short add syntax**
   - Support `ref <link>` as an alternative to `ref add <link>`.

2. **Comment without mandatory quotes**
   - Support `ref <link> this is a comment` without requiring `"..."`.
   - Parsing rule: in short add syntax, all remaining tokens after the link are treated as comment text.

3. **Autocomplete support**
   - Add shell completion for commands/subcommands/options.
   - Include setup instructions for bash/zsh in docs.

4. **Delete-last counter behavior update**
   - When deleting last link(s), the counter should move back to the current tail.
   - Example: add `1,2,3` → delete `3` → add new link → new link gets `3`.
   - Constraint: existing links keep their current numbers.

5. **Command aliases**
   - Accept any unique command prefix, e.g. `edit` can be `e`, `ed`, `edi`, `edit`.
   - Apply the same rule to other commands and subcommands.
   - Ambiguity rule: if a prefix matches multiple commands, do not guess; print a clear error listing candidates.
     - Example: if both `display` and `delete-last` are in scope, `ref d` should return an “ambiguous command” message.
   - Keep canonical commands in help output, and document prefix behavior explicitly.
   - Canonical rename update: use `remove-last` (instead of `delete-last`) and `cleanup` (instead of `clean`).

## Planned Functionality
1. **Add URL**: `ref add *url* *comment*`
   - Functionality: Add a new URL to the CSV file and print its assigned number.
   - Implementation: Read the current CSV, append the new URL and comment, and write back to the file.

2. **Get URL**: `ref get *number*`
   - Functionality: Retrieve and print the URL associated with the given number.
   - Implementation: Read the CSV file, find the URL by number, and print it.

3. **Open URL**: `ref open *number*`
   - Functionality: Open the URL in the default web browser.
   - Implementation: Use the `webbrowser` module to open the URL retrieved from the CSV.

4. **Flush Database**: `ref flush`
   - Functionality: Clear all entries in the CSV file after user confirmation and create a backup.
   - Implementation: Prompt for confirmation, create a backup of the current CSV, and then clear the file.

5. **Display References**: `ref display`
   - Functionality: Display all stored URLs and their associated numbers.
   - Implementation: Read the CSV file and print each entry in a readable format.

6. **Serialize to HTML**: `ref html`
   - Functionality: Convert the stored URLs into an HTML file and open it in a browser.
   - Implementation: Read the CSV, generate HTML content, write to an HTML file, and open it using the `webbrowser` module.

7. **Create Backup**: `ref backup create`
   - Functionality: Create a manual timestamped backup of the CSV file.
   - Implementation: Copy the current CSV into a backup directory with a datetime-based filename.
   - Note: If backup name is omitted, use timestamp format `YYYY-MM-DD_HH-MM-SS`.

8. **List Backups**: `ref backup list`
   - Functionality: Display available backups with creation date and file size.
   - Implementation: Scan the backup directory and print formatted metadata for each backup file.

9. **Restore Backup**: `ref backup restore *name*`, `ref backup restore latest`
   - Functionality: Restore data from a selected backup, or restore the most recent backup with `latest`, after explicit confirmation.
   - Implementation: Ask for confirmation, then replace the active CSV with the selected backup.

10. **Edit Entry**: `ref edit *number* --url ... --comment ...` (should also support `-u` and `-c` -- shorter versions of argnames)
   - Functionality: Update URL and/or comment for an existing entry.
   - Implementation: Locate entry by index, update provided fields, and save the CSV.

11. **Configure Paths**: `ref config --path *dir*`
   - Functionality: Configure custom locations for data and backups.
   - Implementation: Persist configuration in a small settings file and load it on startup.
   - Include HTML output path in config (for example `paths.html_dir`) so users can control where generated HTML is written.

12. **Show Help**: `ref help`, `ref --help`, `ref -h`
   - Functionality: Show usage examples and all available commands.
   - Implementation: Use `argparse` built-in help plus a custom `help` command alias.

13. **Manage Config Values**: `ref config get`, `ref config set`, `ref config reset`, `ref config show`
   - Functionality: Inspect and update configuration values (paths and future settings).
   - Implementation: Read/write `config.json`, validate values, and print effective configuration.

14. **Clean/Delete Application Data**: `ref cleanup`, `ref cleanup --all`, `ref cleanup --yes`
   - Functionality: Remove generated files (HTML/temp), prune backups, or fully delete all app-related folders (config + data + backups).
   - Implementation: Add a staged cleanup flow with explicit confirmation prompts; require `--yes` (or typed confirmation) for full deletion.

15. **Delete Last Entry Only**: `ref remove-last`, `ref remove-last N`
   - Functionality: Delete only the most recently added entry, or the last `N` entries if requested.
   - CLI rule: if `N` is omitted, default to `1` (same behavior as current single delete).
   - Implementation: Remove rows from the end only; never delete from the middle. Ask for confirmation before deletion.
   - Data integrity rule: IDs of existing entries remain immutable; after tail deletion, removed tail IDs can be reused by subsequent adds.

16. **Reveal Storage Locations**: `ref paths` (or `ref config paths`)
   - Functionality: Print absolute paths for config file, CSV file, and backups directory.
   - Implementation: Resolve active paths from config/defaults and display them clearly for the user.

17. **Configurable Confirmations**: `ref config set confirm.<action> true|false`
   - Functionality: Configure which actions require confirmation (for example: `flush`, `backup_restore`, `delete_last`, `clean_all`).
   - Implementation: Store boolean confirmation rules in `config.json` and enforce them in command handlers.

## Implementation Steps
1. **Setup**: Create a new Python script file (e.g., `ref_manager.py`).
2. **CSV Handling**: Implement functions to read from and write to a CSV file using Python's built-in `csv` module.
3. **Command Functions**: Define functions for each command (`add`, `get`, `open`, `flush`, `display`, `html`, `backup create`, `backup list`, `backup restore`, `edit`, `config`, `help`, `config get/set/reset/show`, `clean`, `delete-last`, `paths`).
4. **User Input Handling**: Use `argparse` to handle command-line arguments and route them to the appropriate functions.
   - Add a pre-parser/resolver layer for unique-prefix command resolution before dispatching to handlers.
   - On ambiguous prefix, return exit code `2` with suggested full command names.
5. **Testing**: Test each functionality to ensure it works as expected.
6. **Documentation**: Add comments and usage instructions within the script.
7. **Finalization**: Prepare the script for user path addition and usage.

## Storage Layout (Config + Data)

### Default locations (Linux)
- **Config file**: `~/.config/ref-counter/config.json`
- **Data directory**: `~/.local/share/ref-counter/`
- **Main CSV file**: `~/.local/share/ref-counter/refs.csv`
- **Backups directory**: `~/.local/share/ref-counter/backups/`

### What is stored where
- `config.json`
   - User-defined paths (if changed via `ref config --path`).
   - HTML output location (for example `paths.html_dir`, default: `~/Downloads`).
   - Confirmation preferences per action (for example: `confirm.flush`, `confirm.delete_last`).
   - Optional future settings (default browser behavior, display format, etc.).
- `refs.csv`
   - Canonical URL database.
   - Columns: `id,url,comment,created_at,updated_at`.
- `backups/`
   - Timestamped CSV backups, e.g. `refs_2026-03-16_14-20-30.csv`.

### Path resolution rules
1. If user runs `ref config --path <dir>`, application stores this in `config.json` and uses:
    - `<dir>/refs.csv`
    - `<dir>/backups/`
2. HTML output path is resolved from config key `paths.html_dir`.
3. Default HTML output directory is `~/Downloads` (for browser-friendly access), writing `refs.html` there unless overridden.
4. If no custom path is set, application uses the Linux defaults above.
5. On startup, missing directories/files are created automatically.

### Safety behavior
- Before destructive operations (`flush`, `backup restore`), create auto-backup in the active backups directory.
- Write CSV atomically (temporary file + rename) to reduce corruption risk.
- For full cleanup (`ref clean --all`), require strong confirmation (`--yes` or prompt: `DELETE ALL`).
- Print exactly which directories will be removed before deletion.
- For delete operations, allow removing only trailing entries (`remove-last`), never middle entries.

## Input Validation Rules
- Do **not** validate URL format.
- `comment` is arbitrary text and may be empty.
- For `backup create`, if no name is provided, generate timestamp name automatically.
- For numeric arguments (`number`, `N` in `remove-last N`), require positive integers and return friendly errors.

## Error and Exit Behavior
- `0`: successful command execution.
- `2`: invalid CLI usage/arguments (argparse-level or validation failure).
- `1`: runtime failure (I/O error, missing file, backup not found, schema mismatch, permission issue).
- Print concise human-readable errors to stderr.
- Never partially overwrite data; on write failure keep original files unchanged.

## CSV Schema and Version Handling
- Expected header: `id,url,comment,created_at,updated_at`.
- On load, if schema/header is invalid, print clear error message and stop command.
- Include schema version in `config.json` (for example `schema_version: 1`) for future migrations.

## Test Scope (Brief)
- CLI parsing tests for all commands and flags.
- Prefix parsing tests: unique-prefix success (`e` -> `edit`) and ambiguity failures (`d` -> multiple matches).
- Remove-last parsing tests: default count (`ref remove-last` -> 1) and positional count (`ref remove-last 3`).
- Data behavior tests for immutable numbering and delete-last semantics.
- Safety tests for confirmation-required operations.
- File path/config tests (defaults, overrides, `paths` output).
- Backup and restore tests, including timestamp naming, `restore latest`, and missing backup handling.

## Packaging and Runtime Details
- Provide executable command `ref` via Python entry point.
- Suggested structure:
   - `pyproject.toml` with `[project.scripts] ref = "ref_manager:main"`
   - Main module exposes `main()`.
- Local install workflow (editable mode) should be documented so command is available in shell.
- No external dependencies required for MVP.

## Conclusion
This plan outlines the necessary steps to create a simple URL management script in Python. The implementation will focus on readability and ease of use, ensuring that no external dependencies are required.