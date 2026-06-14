"""Ambient capture watcher — ports cntxt's JSONL reader/file-watcher.

Reads Claude Code session transcripts at ~/.claude/projects/**/*.jsonl, normalizes
them to {role, content} messages, derives the repo scope from each line's `cwd`,
and POSTs batches to the memory-core /capture endpoint (fire-and-forget). This is
the ambient path (2-3s) — the proxy can also POST /capture directly; both converge
on the same async two-pass extraction.

Tool-artifact hygiene (cntxt lesson: tool-artifact leakage drops extraction to 0%):
we keep user text + assistant text blocks and DROP thinking blocks and raw
tool_use / tool_result payloads.

Run:
  python jsonl_capture.py --once          # backfill: process everything once
  python jsonl_capture.py                  # watch forever, batching new lines
  python jsonl_capture.py --repo demo/x    # force a repo scope instead of deriving from cwd
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Iterator, Optional

import httpx

import config

PROJECTS_DIR = Path(os.path.expanduser(os.getenv("CLAUDE_PROJECTS_DIR", "~/.claude/projects")))
MEMORY_URL = os.getenv("MEMORY_URL", f"http://localhost:{config.MEMORY_PORT}")
POLL_SECS = float(os.getenv("CAPTURE_POLL_SECS", "5"))
BATCH = config.CAPTURE_BATCH_MESSAGES  # 10


def _text(content) -> str:
    """Flatten a message's content to plain text, dropping tool/thinking noise."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for b in content:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text" and b.get("text"):
                out.append(b["text"])
            # skip 'thinking', 'tool_use', 'tool_result' on purpose
        return "\n".join(out)
    return ""


def repo_for(cwd: Optional[str], branch: Optional[str], override: Optional[str]) -> str:
    if override:
        return override
    if not cwd:
        return "unknown"
    # scope=repo: deterministic from the working dir basename (proxy uses the same idea).
    return os.path.basename(cwd.rstrip("/")) or "unknown"


def parse_lines(lines: Iterator[str], override: Optional[str] = None):
    """Yield (repo, session_id, message) for each user/assistant turn with real text."""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") not in ("user", "assistant"):
            continue
        msg = d.get("message") or {}
        text = _text(msg.get("content"))
        if not text.strip():
            continue
        repo = repo_for(d.get("cwd"), d.get("gitBranch"), override)
        yield repo, d.get("sessionId"), {"role": msg.get("role", d["type"]), "content": text}


def _post_capture(client: httpx.Client, repo: str, session_id: str, messages: list) -> None:
    if not messages:
        return
    try:
        client.post(f"{MEMORY_URL}/capture",
                    json={"repo": repo, "messages": messages, "answer": None,
                          "session_id": session_id})
        print(f"[jsonl_capture] posted {len(messages)} msgs repo={repo} session={session_id}")
    except Exception as e:
        print(f"[jsonl_capture] capture post failed (fail-open): {e}")


def process_file(client: httpx.Client, path: Path, start_offset: int, override: Optional[str]) -> int:
    """Process from byte offset; batch by BATCH messages; return new offset."""
    with open(path, "r") as fh:
        fh.seek(start_offset)
        chunk = fh.read()
        new_offset = fh.tell()
    if not chunk:
        return start_offset

    batch, repo, session = [], None, None
    for r, s, m in parse_lines(chunk.splitlines(), override):
        repo, session = r, s
        batch.append(m)
        if len(batch) >= BATCH:
            _post_capture(client, repo, session, batch)
            batch = []
    if batch:
        _post_capture(client, repo, session, batch)
    return new_offset


def run(once: bool, override: Optional[str]) -> None:
    offsets: dict[str, int] = {}
    print(f"[jsonl_capture] watching {PROJECTS_DIR} -> {MEMORY_URL}/capture (once={once})")
    with httpx.Client(timeout=130.0) as client:
        while True:
            for path in PROJECTS_DIR.glob("**/*.jsonl"):
                key = str(path)
                start = offsets.get(key, 0)
                try:
                    offsets[key] = process_file(client, path, start, override)
                except FileNotFoundError:
                    continue
            if once:
                return
            time.sleep(POLL_SECS)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="process existing files once and exit")
    ap.add_argument("--repo", default=None, help="force a repo scope instead of deriving from cwd")
    args = ap.parse_args()
    run(args.once, args.repo)
