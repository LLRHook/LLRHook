#!/usr/bin/env python3
"""Keep a per-machine ledger of coding-agent token usage.

Claude Code and Codex delete old logs, so every export merges into
data/usage/<machine>.json and a day's total can only grow. Each machine writes
its own file, so several machines can publish without conflicts.

Row: [day, provider, model, input, cache_read, cache_write, output, usd]
"""

import argparse
import json
import os
import subprocess
import tempfile
from datetime import date, datetime, time, timedelta
from pathlib import Path

import usage_logs as logs

REPO = Path(__file__).resolve().parent.parent
HOME = Path.home()
KEEP_DAYS = 400


def merge(ledger: dict, rows) -> None:
    """Keep the larger reading of each (day, provider, model)."""
    for row in rows:
        key, values = tuple(row[:3]), list(row[3:])
        old = ledger.get(key)
        if old is None or (sum(values[:4]), values[4]) > (sum(old[:4]), old[4]):
            ledger[key] = values


def from_logs(days: int) -> list[list]:
    since = int(datetime.combine(date.today() - timedelta(days=days - 1), time.min).timestamp() * 1000)
    rates_path = HOME / ".t3" / "userdata" / "usage-model-rates.json"
    rates = logs.load_rates(rates_path) if rates_path.exists() else {}
    records = []
    for root in sorted(HOME.glob(".claude*/projects")):
        records += logs.parse_claude(root, since)
    for pattern in (".codex*/sessions", ".codex*/archived_sessions"):
        for root in sorted(HOME.glob(pattern)):
            records += logs.parse_codex(root, since)
    totals: dict[tuple, list] = {}
    for rec in dict.fromkeys(records):  # the same record can sit in two folders
        day = datetime.fromtimestamp(rec.ts_ms / 1000).date().isoformat()
        values = totals.setdefault((day, rec.provider, rec.model), [0, 0, 0, 0, 0.0])
        for index, count in enumerate((rec.input, rec.cache_read, rec.cache_write, rec.output)):
            values[index] += count
        values[4] += logs.record_cost(rec, rates)
    return [[*key, *values[:4], round(values[4], 4)] for key, values in totals.items()]


def from_t3() -> list[list]:
    """T3 Code remembers usage after the logs are gone. Optional and undocumented."""
    path = HOME / ".t3" / "userdata" / "usage-summary-cache-v1.json"
    fields = ("uncachedInputTokens", "cachedInputTokens", "cacheCreationTokens", "outputTokens")
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))["entries"]
        rows = []
        for entry in entries:
            totals: dict[tuple, list] = {}  # one summary can split a model across sources
            for bucket in entry["summary"]["buckets"]:
                key = (bucket["day"], bucket["provider"], bucket["model"])
                values = totals.setdefault(key, [0, 0, 0, 0, 0.0])
                for index, field in enumerate(fields):
                    values[index] += int(bucket["totals"][field])
                values[4] += bucket.get("costUsd") or 0.0
            rows += [[*key, *values[:4], round(values[4], 4)] for key, values in totals.items()]
        return rows
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"T3 history skipped: {error!r}")
        return []


def from_git_history() -> list[list]:
    """Recover days that the old single-file export published and later dropped."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True,
                              text=True, encoding="utf-8", check=True).stdout
    best: dict[tuple, list] = {}
    for commit in git("log", "--format=%H", "--", "data/usage.json").split():
        try:
            rows = json.loads(git("show", f"{commit}:data/usage.json"))["rows"]
        except (subprocess.CalledProcessError, ValueError, KeyError):
            continue  # the commit that removed the file
        for row in rows:
            key = tuple(row[:4])
            if key not in best or sum(row[4:8]) > sum(best[key][4:8]):
                best[key] = row
    totals: dict[tuple, list] = {}
    for row in best.values():
        values = totals.setdefault(tuple(row[:3]), [0, 0, 0, 0, 0.0])
        for index in range(5):
            values[index] += row[4 + index]
    return [[*key, *values[:4], round(values[4], 4)] for key, values in totals.items()]


def write_ledger(path: Path, rows: list[list], updated: str | None = None) -> None:
    """Write a ledger JSON file atomically so an interrupted run cannot corrupt history."""
    timestamp = updated or datetime.now().astimezone().isoformat(timespec="seconds")
    body = ",\n".join(json.dumps(row, separators=(",", ":")) for row in rows)
    payload = f'{{"version":2,"updated":"{timestamp}","rows":[\n{body}\n]}}\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("machine", help="ledger name, for example mac, desktop or linux")
    parser.add_argument("--days", type=int, default=45, help="how far back to read logs")
    parser.add_argument("--recover-git", action="store_true", help="also merge the old data/usage.json history")
    args = parser.parse_args()
    if not args.machine.isalnum():
        parser.error("machine must be letters and digits only")

    path = REPO / "data" / "usage" / f"{args.machine}.json"
    ledger: dict[tuple, list] = {}
    if path.exists():
        merge(ledger, json.loads(path.read_text(encoding="utf-8"))["rows"])
    before = sum(sum(v[:4]) for v in ledger.values())
    merge(ledger, from_logs(args.days))
    merge(ledger, from_t3())
    if args.recover_git:
        merge(ledger, from_git_history())
    cutoff = (date.today() - timedelta(days=KEEP_DAYS)).isoformat()
    rows = sorted([*key, *values] for key, values in ledger.items() if key[0] >= cutoff and sum(values[:4]))
    write_ledger(path, rows)
    after = sum(sum(row[3:7]) for row in rows)
    print(f"{args.machine}: {before / 1e9:.2f}B -> {after / 1e9:.2f}B tokens, {len(rows)} rows")


if __name__ == "__main__":
    main()
