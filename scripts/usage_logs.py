"""Read token counts from local Claude Code and Codex logs."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import NamedTuple


class Record(NamedTuple):
    ts_ms: int
    provider: str
    model: str
    session: str
    input: int
    cache_read: int
    cache_write: int
    output: int

    @property
    def tokens(self) -> int:
        return self.input + self.cache_read + self.cache_write + self.output


def _iter_recent_jsonl(root: Path, since_ms: int) -> list[Path]:
    root = root.expanduser().resolve()
    root_str = str(root)
    if os.name == "nt" and not root_str.startswith("\\\\?\\"):
        # Extended-length paths use a different prefix on network shares.
        root_str = ("\\\\?\\UNC\\" + root_str[2:] if root_str.startswith("\\\\")
                    else "\\\\?\\" + root_str)
    paths: list[Path] = []
    stack = [root_str]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.name.endswith(".jsonl") and entry.stat().st_mtime * 1000 >= since_ms:
                            paths.append(Path(entry.path))
                    except OSError:
                        continue
        except OSError:
            continue
    paths.sort()
    return paths


def _parse_ts_ms(timestamp: str) -> int:
    return int(datetime.fromisoformat(timestamp).timestamp() * 1000)


def parse_claude(root: Path, since_ms: int) -> list[Record]:
    records: dict[str, Record] = {}
    for path in _iter_recent_jsonl(root, since_ms):
        try:
            stream = path.open("rb")
        except OSError:
            continue
        with stream:
            for raw in stream:
                # JSON object keys can be unicode-escaped. In that uncommon case
                # let the parser decide whether the line contains usage data.
                if b"\\u" not in raw and (b'"usage"' not in raw or b'"message"' not in raw):
                    continue
                try:
                    event = json.loads(raw.decode("utf-8", errors="replace"))
                    message = event["message"]
                    usage = message["usage"]
                    model = message["model"]
                    if not usage or not model or model == "<synthetic>":
                        continue
                    ts_ms = _parse_ts_ms(event["timestamp"])
                    key = f'{message["id"]}:{event.get("requestId", "")}'
                    records[key] = Record(
                        ts_ms, "claude", model, event["sessionId"],
                        int(usage.get("input_tokens", 0)),
                        int(usage.get("cache_read_input_tokens", 0)),
                        int(usage.get("cache_creation_input_tokens", 0)),
                        int(usage.get("output_tokens", 0)),
                    )
                except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError):
                    continue
    return [rec for rec in records.values() if rec.ts_ms >= since_ms]


def parse_codex(root: Path, since_ms: int) -> list[Record]:
    records = []
    for path in _iter_recent_jsonl(root, since_ms):
        try:
            stream = path.open("rb")
        except OSError:
            continue
        session = ""
        model = None
        previous_total = None
        with stream:
            for raw in stream:
                if (b"\\u" not in raw and b'"token_count"' not in raw
                        and b'"turn_context"' not in raw and b'"session_meta"' not in raw):
                    continue
                try:
                    event = json.loads(raw.decode("utf-8", errors="replace"))
                    payload = event["payload"]
                    if event["type"] == "session_meta":
                        session = session or payload["id"]  # forks append the parent's meta
                    elif event["type"] == "turn_context":
                        model = payload.get("model")
                    elif event["type"] == "event_msg" and payload.get("type") == "token_count":
                        info = payload.get("info")
                        if info is None:
                            continue
                        total = info["total_token_usage"]["total_tokens"]
                        duplicate = total == previous_total
                        previous_total = total
                        if duplicate or not model:
                            continue
                        usage = info["last_token_usage"]
                        cached = int(usage.get("cached_input_tokens", 0))
                        write = int(usage.get("cache_write_input_tokens", 0))
                        ts_ms = _parse_ts_ms(event["timestamp"])
                        if ts_ms >= since_ms:
                            records.append(Record(
                                ts_ms, "codex", model, session,
                                max(0, int(usage.get("input_tokens", 0)) - cached - write),
                                cached, write, int(usage.get("output_tokens", 0)),
                            ))
                except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError):
                    continue
    return records


def load_rates(rates_path: Path) -> dict[str, dict]:
    with rates_path.open(encoding="utf-8") as stream:
        return json.load(stream)["document"]


def record_cost(rec: Record, rates: dict) -> float:
    rate = rates.get(rec.model) or {}
    return float(
        rec.input * (rate.get("input_cost_per_token") or 0)
        + rec.cache_read * (rate.get("cache_read_input_token_cost") or 0)
        + rec.cache_write * (rate.get("cache_creation_input_token_cost") or 0)
        + rec.output * (rate.get("output_cost_per_token") or 0)
    )
