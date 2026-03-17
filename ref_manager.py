from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
import tempfile
import webbrowser
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

APP_NAME = "ref-counter"
SCHEMA_VERSION = 1
CSV_HEADER = ["id", "url", "comment", "created_at", "updated_at"]
TOP_LEVEL_COMMANDS = [
    "add",
    "get",
    "open",
    "flush",
    "display",
    "html",
    "backup",
    "edit",
    "config",
    "cleanup",
    "remove-last",
    "paths",
    "help",
    "completion",
]
BACKUP_SUBCOMMANDS = ["create", "list", "restore"]
CONFIG_SUBCOMMANDS = ["get", "set", "reset", "show", "paths"]


class CliValidationError(Exception):
    """Raised for argument/value validation issues mapped to exit code 2."""


@dataclass(frozen=True)
class AppPaths:
    config_dir: Path
    config_file: Path
    data_dir: Path
    csv_file: Path
    backup_dir: Path
    html_dir: Path
    html_file: Path


def timestamp_name() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def default_config() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "paths": {
            "data_dir": str(Path.home() / ".local" / "share" / APP_NAME),
            "html_dir": str(Path.home() / "Downloads"),
        },
        "confirm": {
            "flush": True,
            "backup_restore": True,
            "delete_last": True,
            "clean_all": True,
        },
        "sequence": {
            "next_id": 1,
        },
    }


def default_config_paths() -> tuple[Path, Path]:
    config_dir = Path.home() / ".config" / APP_NAME
    config_file = config_dir / "config.json"
    return config_dir, config_file


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=str(path.parent)) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)
    tmp_path.replace(path)


def save_config(config_file: Path, config: dict[str, Any]) -> None:
    payload = json.dumps(config, indent=2, sort_keys=True)
    atomic_write_text(config_file, payload + "\n")


def load_config() -> tuple[dict[str, Any], AppPaths]:
    config_dir, config_file = default_config_paths()
    if not config_file.exists():
        config = default_config()
        save_config(config_file, config)
    else:
        try:
            config = json.loads(config_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Invalid config JSON: {exc}") from exc

    config.setdefault("schema_version", SCHEMA_VERSION)
    config.setdefault("paths", {})
    config.setdefault("confirm", {})
    config.setdefault("sequence", {})

    for action, default in default_config()["confirm"].items():
        config["confirm"].setdefault(action, default)

    if "next_id" not in config["sequence"]:
        config["sequence"]["next_id"] = 1

    data_dir_raw = config["paths"].get("data_dir") or str(Path.home() / ".local" / "share" / APP_NAME)
    data_dir = Path(data_dir_raw).expanduser().resolve()
    html_dir_raw = config["paths"].get("html_dir") or str(Path.home() / "Downloads")
    html_dir = Path(html_dir_raw).expanduser().resolve()

    paths = AppPaths(
        config_dir=config_dir,
        config_file=config_file,
        data_dir=data_dir,
        csv_file=data_dir / "refs.csv",
        backup_dir=data_dir / "backups",
        html_dir=html_dir,
        html_file=html_dir / "refs.html",
    )

    return config, paths


def ensure_storage(paths: AppPaths) -> None:
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    paths.data_dir.mkdir(parents=True, exist_ok=True)
    paths.backup_dir.mkdir(parents=True, exist_ok=True)
    paths.html_dir.mkdir(parents=True, exist_ok=True)
    if not paths.csv_file.exists():
        write_csv_rows(paths.csv_file, [])


def write_csv_rows(csv_path: Path, rows: list[dict[str, str]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", delete=False, dir=str(csv_path.parent)) as tmp:
        writer = csv.DictWriter(tmp, fieldnames=CSV_HEADER)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in CSV_HEADER})
        tmp_path = Path(tmp.name)
    tmp_path.replace(csv_path)


def read_csv_rows(csv_path: Path) -> list[dict[str, str]]:
    if not csv_path.exists():
        write_csv_rows(csv_path, [])

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            raise RuntimeError("CSV is empty. Expected header row.")

    if header != CSV_HEADER:
        raise RuntimeError(
            "CSV schema mismatch. Expected header: "
            + ",".join(CSV_HEADER)
            + ". Please fix or restore from backup."
        )

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        dict_reader = csv.DictReader(fh)
        rows = [dict(row) for row in dict_reader]
    return rows


def ensure_next_id(config: dict[str, Any], rows: list[dict[str, str]]) -> None:
    max_id = 0
    for row in rows:
        try:
            rid = int(row["id"])
        except (ValueError, KeyError, TypeError):
            continue
        max_id = max(max_id, rid)

    try:
        next_id = int(config["sequence"].get("next_id", 1))
    except (TypeError, ValueError):
        next_id = 1

    if next_id <= max_id:
        config["sequence"]["next_id"] = max_id + 1


def recalc_next_id(config: dict[str, Any], rows: list[dict[str, str]]) -> None:
    max_id = 0
    for row in rows:
        try:
            rid = int(row["id"])
        except (ValueError, KeyError, TypeError):
            continue
        max_id = max(max_id, rid)
    config.setdefault("sequence", {})
    config["sequence"]["next_id"] = max_id + 1


def resolve_unique_prefix(token: str, candidates: list[str], kind: str) -> str:
    if token in candidates:
        return token

    matches = [c for c in candidates if c.startswith(token)]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise CliValidationError(
            f"Ambiguous {kind} '{token}'. Matches: {', '.join(matches)}"
        )
    raise CliValidationError(f"Unknown {kind} '{token}'.")


def looks_like_link(value: str) -> bool:
    lowered = value.lower()
    return "://" in lowered or lowered.startswith("www.")


def normalize_argv(argv: list[str]) -> list[str]:
    if not argv:
        return argv

    first = argv[0]

    if first in {"-h", "--help"}:
        return ["help"]
    if first.startswith("-"):
        return argv

    try:
        resolved_first = resolve_unique_prefix(first, TOP_LEVEL_COMMANDS, "command")
    except CliValidationError as exc:
        if looks_like_link(first):
            return ["add", first, *argv[1:]]
        raise exc

    normalized = [resolved_first, *argv[1:]]

    if resolved_first == "backup" and len(normalized) >= 2 and not normalized[1].startswith("-"):
        normalized[1] = resolve_unique_prefix(normalized[1], BACKUP_SUBCOMMANDS, "backup subcommand")

    if resolved_first == "config":
        idx = 1
        while idx < len(normalized) and normalized[idx].startswith("-"):
            flag = normalized[idx]
            if flag == "--path":
                idx += 2
            else:
                idx += 1
        if idx < len(normalized) and not normalized[idx].startswith("-"):
            normalized[idx] = resolve_unique_prefix(
                normalized[idx], CONFIG_SUBCOMMANDS, "config subcommand"
            )

    return normalized


def get_bool(config: dict[str, Any], key: str, default: bool = True) -> bool:
    value = config.get("confirm", {}).get(key, default)
    return bool(value)


def confirm_action(config: dict[str, Any], action: str, message: str, force_yes: bool = False) -> bool:
    if force_yes:
        return True
    if not get_bool(config, action, True):
        return True

    answer = input(f"{message} [y/N]: ").strip().lower()
    return answer in {"y", "yes"}


def backup_create(paths: AppPaths, name: str | None = None) -> Path:
    if not name:
        name = timestamp_name()

    safe_name = name.strip().replace(" ", "_")
    if not safe_name.endswith(".csv"):
        safe_name += ".csv"

    target = paths.backup_dir / safe_name
    shutil.copy2(paths.csv_file, target)
    return target


def create_auto_backup(paths: AppPaths, reason: str) -> Path:
    return backup_create(paths, f"auto_{reason}_{timestamp_name()}")


def latest_backup_path(paths: AppPaths) -> Path:
    backups = [path for path in paths.backup_dir.glob("*.csv") if path.is_file()]
    if not backups:
        raise RuntimeError("No backups available.")
    return max(backups, key=lambda path: path.stat().st_mtime)


def parse_positive_int(value: str, field_name: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise CliValidationError(f"{field_name} must be a positive integer.") from exc
    if parsed <= 0:
        raise CliValidationError(f"{field_name} must be a positive integer.")
    return parsed


def require_row_by_id(rows: list[dict[str, str]], rid: int) -> dict[str, str]:
    for row in rows:
        if row.get("id") == str(rid):
            return row
    raise RuntimeError(f"Reference with id={rid} not found.")


def print_paths(paths: AppPaths) -> None:
    print(f"config_file: {paths.config_file}")
    print(f"data_dir:    {paths.data_dir}")
    print(f"csv_file:    {paths.csv_file}")
    print(f"backup_dir:  {paths.backup_dir}")
    print(f"html_file:   {paths.html_file}")


def config_get(config: dict[str, Any], dotted_key: str) -> Any:
    cur: Any = config
    for part in dotted_key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise RuntimeError(f"Config key not found: {dotted_key}")
        cur = cur[part]
    return cur


def config_set(config: dict[str, Any], dotted_key: str, raw_value: str) -> None:
    parts = dotted_key.split(".")
    cur: dict[str, Any] = config
    for part in parts[:-1]:
        if part not in cur or not isinstance(cur[part], dict):
            cur[part] = {}
        cur = cur[part]

    key = parts[-1]

    if dotted_key.startswith("confirm."):
        lowered = raw_value.lower()
        if lowered not in {"true", "false"}:
            raise CliValidationError("Confirmation values must be true or false.")
        cur[key] = lowered == "true"
        return

    if dotted_key == "paths.data_dir":
        cur[key] = str(Path(raw_value).expanduser().resolve())
        return

    if dotted_key == "paths.html_dir":
        cur[key] = str(Path(raw_value).expanduser().resolve())
        return

    if dotted_key == "schema_version":
        cur[key] = parse_positive_int(raw_value, "schema_version")
        return

    if raw_value.lower() in {"true", "false"}:
        cur[key] = raw_value.lower() == "true"
        return

    cur[key] = raw_value


def cmd_add(args: argparse.Namespace, config: dict[str, Any], paths: AppPaths) -> int:
    rows = read_csv_rows(paths.csv_file)
    recalc_next_id(config, rows)

    new_id = int(config["sequence"]["next_id"])
    ts = now_iso()
    rows.append(
        {
            "id": str(new_id),
            "url": args.url,
            "comment": " ".join(args.comment) if args.comment else "",
            "created_at": ts,
            "updated_at": ts,
        }
    )

    write_csv_rows(paths.csv_file, rows)
    config["sequence"]["next_id"] = new_id + 1
    save_config(paths.config_file, config)

    print(new_id)
    return 0


def cmd_get(args: argparse.Namespace, _: dict[str, Any], paths: AppPaths) -> int:
    rid = parse_positive_int(args.number, "number")
    rows = read_csv_rows(paths.csv_file)
    row = require_row_by_id(rows, rid)
    print(row["url"])
    return 0


def cmd_open(args: argparse.Namespace, _: dict[str, Any], paths: AppPaths) -> int:
    rid = parse_positive_int(args.number, "number")
    rows = read_csv_rows(paths.csv_file)
    row = require_row_by_id(rows, rid)
    webbrowser.open(row["url"])
    print(f"Opened id={rid}")
    return 0


def cmd_flush(_: argparse.Namespace, config: dict[str, Any], paths: AppPaths) -> int:
    rows = read_csv_rows(paths.csv_file)
    if not rows:
        print("Already empty.")
        return 0

    if not confirm_action(config, "flush", "Flush all references?"):
        print("Canceled.")
        return 0

    create_auto_backup(paths, "flush")
    write_csv_rows(paths.csv_file, [])
    config["sequence"]["next_id"] = 1
    save_config(paths.config_file, config)
    print("Flushed all references.")
    return 0


def cmd_display(_: argparse.Namespace, __: dict[str, Any], paths: AppPaths) -> int:
    rows = read_csv_rows(paths.csv_file)
    if not rows:
        print("No references.")
        return 0

    for row in rows:
        print(f"{row['id']:>5} | {row['url']} | {row['comment']}")
    return 0


def cmd_html(_: argparse.Namespace, __: dict[str, Any], paths: AppPaths) -> int:
    rows = read_csv_rows(paths.csv_file)
    out_file = paths.html_file
    out_file.parent.mkdir(parents=True, exist_ok=True)

    items = []
    for row in rows:
        rid = row["id"]
        url = row["url"]
        comment = row["comment"]
        items.append(f'<li><strong>{rid}</strong> - <a href="{url}">{url}</a> - {comment}</li>')

    html = "\n".join(
        [
            "<!doctype html>",
            "<html><head><meta charset='utf-8'><title>References</title></head><body>",
            "<h1>References</h1>",
            "<ul>",
            *items,
            "</ul>",
            "</body></html>",
        ]
    )

    atomic_write_text(out_file, html)
    webbrowser.open(out_file.as_uri())
    print(f"Wrote {out_file}")
    return 0


def cmd_backup(args: argparse.Namespace, config: dict[str, Any], paths: AppPaths) -> int:
    if args.backup_command == "create":
        target = backup_create(paths, args.name)
        print(target)
        return 0

    if args.backup_command == "list":
        entries = sorted(paths.backup_dir.glob("*.csv"))
        if not entries:
            print("No backups.")
            return 0
        for p in entries:
            st = p.stat()
            mtime = datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
            print(f"{p.name}\t{st.st_size} bytes\t{mtime}")
        return 0

    if args.backup_command == "restore":
        if args.name == "latest":
            backup_path = latest_backup_path(paths)
        else:
            backup_path = paths.backup_dir / args.name
        if not backup_path.exists():
            raise RuntimeError(f"Backup not found: {args.name}")

        if not confirm_action(config, "backup_restore", f"Restore backup '{backup_path.name}'?"):
            print("Canceled.")
            return 0

        create_auto_backup(paths, "before_restore")
        rows = read_csv_rows(backup_path)
        write_csv_rows(paths.csv_file, rows)
        recalc_next_id(config, rows)
        save_config(paths.config_file, config)

        print(f"Restored from {backup_path.name}")
        return 0

    raise CliValidationError("Missing backup command. Use: create, list, restore")


def cmd_edit(args: argparse.Namespace, _: dict[str, Any], paths: AppPaths) -> int:
    rid = parse_positive_int(args.number, "number")
    if args.url is None and args.comment is None:
        raise CliValidationError("edit requires --url/-u and/or --comment/-c")

    rows = read_csv_rows(paths.csv_file)
    row = require_row_by_id(rows, rid)

    if args.url is not None:
        row["url"] = args.url
    if args.comment is not None:
        row["comment"] = args.comment
    row["updated_at"] = now_iso()

    write_csv_rows(paths.csv_file, rows)
    print(f"Updated id={rid}")
    return 0


def cmd_config(args: argparse.Namespace, config: dict[str, Any], paths: AppPaths) -> int:
    if args.path is not None:
        config_set(config, "paths.data_dir", args.path)
        save_config(paths.config_file, config)
        _, new_paths = load_config()
        ensure_storage(new_paths)
        print(f"Updated data path: {new_paths.data_dir}")
        return 0

    sub = args.config_command

    if sub in {None, "show"}:
        print(json.dumps(config, indent=2, sort_keys=True))
        return 0

    if sub == "get":
        value = config_get(config, args.key)
        if isinstance(value, (dict, list)):
            print(json.dumps(value, indent=2, sort_keys=True))
        else:
            print(value)
        return 0

    if sub == "set":
        config_set(config, args.key, args.value)
        save_config(paths.config_file, config)
        # If data dir changed, ensure it exists.
        _, refreshed = load_config()
        ensure_storage(refreshed)
        print("Config updated.")
        return 0

    if sub == "reset":
        if not confirm_action({"confirm": {"clean_all": True}}, "clean_all", "Reset config to defaults?"):
            print("Canceled.")
            return 0
        new_config = default_config()
        save_config(paths.config_file, new_config)
        _, refreshed = load_config()
        ensure_storage(refreshed)
        print("Config reset.")
        return 0

    if sub == "paths":
        print_paths(paths)
        return 0

    raise CliValidationError("Unknown config subcommand.")


def cmd_clean(args: argparse.Namespace, config: dict[str, Any], paths: AppPaths) -> int:
    if args.all:
        targets = [paths.config_dir, paths.data_dir]
        print("Will remove:")
        for t in targets:
            print(f"- {t}")

        if args.yes:
            allowed = True
        else:
            if get_bool(config, "clean_all", True):
                phrase = input("Type DELETE ALL to continue: ").strip()
                allowed = phrase == "DELETE ALL"
            else:
                allowed = True

        if not allowed:
            print("Canceled.")
            return 0

        if paths.data_dir.exists():
            shutil.rmtree(paths.data_dir)
        if paths.config_dir.exists():
            shutil.rmtree(paths.config_dir)
        print("All application folders removed.")
        return 0

    removed: list[Path] = []
    for p in paths.data_dir.glob("*.html"):
        p.unlink(missing_ok=True)
        removed.append(p)
    for p in paths.data_dir.glob("*.tmp"):
        p.unlink(missing_ok=True)
        removed.append(p)
    if paths.html_file.exists():
        paths.html_file.unlink(missing_ok=True)
        removed.append(paths.html_file)

    if not removed:
        print("Nothing to clean.")
    else:
        print(f"Removed {len(removed)} generated files.")
    return 0


def cmd_delete_last(args: argparse.Namespace, config: dict[str, Any], paths: AppPaths) -> int:
    count_raw = args.n if args.n is not None else "1"
    count = parse_positive_int(str(count_raw), "N")
    rows = read_csv_rows(paths.csv_file)
    if not rows:
        print("No references to delete.")
        return 0

    if count > len(rows):
        raise RuntimeError(f"Cannot delete last {count}; only {len(rows)} references exist.")

    if not confirm_action(config, "delete_last", f"Delete last {count} entr{'y' if count == 1 else 'ies'}?"):
        print("Canceled.")
        return 0

    del rows[-count:]
    write_csv_rows(paths.csv_file, rows)
    recalc_next_id(config, rows)
    save_config(paths.config_file, config)
    print(f"Deleted {count} entr{'y' if count == 1 else 'ies'}.")
    return 0


def build_bash_completion_script() -> str:
    top = " ".join(TOP_LEVEL_COMMANDS)
    backup = " ".join(BACKUP_SUBCOMMANDS)
    config = " ".join(CONFIG_SUBCOMMANDS)
    return "\n".join(
        [
            "_ref_complete() {",
            "  local cur prev words cword",
            "  _init_completion -n : || return",
            "  if [[ ${cword} -eq 1 ]]; then",
            f"    COMPREPLY=( $(compgen -W \"{top}\" -- \"$cur\") )",
            "    return",
            "  fi",
            "  case \"${words[1]}\" in",
            "    backup)",
            f"      COMPREPLY=( $(compgen -W \"{backup}\" -- \"$cur\") )",
                "      ;;",
                "    config)",
            f"      COMPREPLY=( $(compgen -W \"{config}\" -- \"$cur\") )",
                "      ;;",
                "    *)",
            "      COMPREPLY=()",
                "      ;;",
                "  esac",
            "}",
            "complete -F _ref_complete ref",
        ]
    )


def cmd_completion(args: argparse.Namespace, _: dict[str, Any], __: AppPaths) -> int:
    if args.shell != "bash":
        raise CliValidationError("Only bash completion is currently supported.")
    print(build_bash_completion_script())
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ref", description="Reference counter / URL manager")
    sub = parser.add_subparsers(dest="command")

    p_add = sub.add_parser("add", help="Add URL with optional comment")
    p_add.add_argument("url")
    p_add.add_argument("comment", nargs="*")

    p_get = sub.add_parser("get", help="Get URL by id")
    p_get.add_argument("number")

    p_open = sub.add_parser("open", help="Open URL by id")
    p_open.add_argument("number")

    sub.add_parser("flush", help="Delete all references")
    sub.add_parser("display", help="Display all references")
    sub.add_parser("html", help="Generate and open HTML view")

    p_backup = sub.add_parser("backup", help="Backup operations")
    bsub = p_backup.add_subparsers(dest="backup_command")

    p_backup_create = bsub.add_parser("create", help="Create backup")
    p_backup_create.add_argument("name", nargs="?", help="Optional backup filename")

    bsub.add_parser("list", help="List backups")

    p_backup_restore = bsub.add_parser("restore", help="Restore backup")
    p_backup_restore.add_argument("name", help="Backup filename in backup directory or 'latest'")

    p_edit = sub.add_parser("edit", help="Edit existing entry")
    p_edit.add_argument("number")
    p_edit.add_argument("-u", "--url")
    p_edit.add_argument("-c", "--comment")

    p_config = sub.add_parser("config", help="Configuration")
    p_config.add_argument("--path", help="Set data directory path")
    csub = p_config.add_subparsers(dest="config_command")

    p_config_get = csub.add_parser("get", help="Get config key")
    p_config_get.add_argument("key")

    p_config_set = csub.add_parser("set", help="Set config key value")
    p_config_set.add_argument("key")
    p_config_set.add_argument("value")

    csub.add_parser("reset", help="Reset config to defaults")
    csub.add_parser("show", help="Show full config")
    csub.add_parser("paths", help="Show resolved paths")

    p_clean = sub.add_parser("cleanup", help="Clean generated files or remove all app data")
    p_clean.add_argument("--all", action="store_true", help="Delete all app folders")
    p_clean.add_argument("--yes", action="store_true", help="Skip interactive confirmation")

    p_delete_last = sub.add_parser("remove-last", help="Delete only trailing entries")
    p_delete_last.add_argument("n", nargs="?", help="How many trailing entries to remove (default: 1)")

    sub.add_parser("paths", help="Show config and data paths")
    sub.add_parser("help", help="Show help")

    p_completion = sub.add_parser("completion", help="Print shell completion script")
    p_completion.add_argument("shell", nargs="?", default="bash", choices=["bash"], help="Shell type")

    return parser


def run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if args.command in {None, "help"}:
        parser.print_help()
        return 0

    config, paths = load_config()

    if args.command != "cleanup" or not args.all:
        ensure_storage(paths)

    if args.command == "add":
        return cmd_add(args, config, paths)
    if args.command == "get":
        return cmd_get(args, config, paths)
    if args.command == "open":
        return cmd_open(args, config, paths)
    if args.command == "flush":
        return cmd_flush(args, config, paths)
    if args.command == "display":
        return cmd_display(args, config, paths)
    if args.command == "html":
        return cmd_html(args, config, paths)
    if args.command == "backup":
        return cmd_backup(args, config, paths)
    if args.command == "edit":
        return cmd_edit(args, config, paths)
    if args.command == "config":
        return cmd_config(args, config, paths)
    if args.command == "cleanup":
        return cmd_clean(args, config, paths)
    if args.command == "remove-last":
        return cmd_delete_last(args, config, paths)
    if args.command == "paths":
        print_paths(paths)
        return 0
    if args.command == "completion":
        return cmd_completion(args, config, paths)

    raise CliValidationError("Unknown command")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()

    try:
        raw_argv = sys.argv[1:] if argv is None else argv
        normalized_argv = normalize_argv(raw_argv)
        args = parser.parse_args(normalized_argv)
        return run(args, parser)
    except CliValidationError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Canceled.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
