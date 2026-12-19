"""Static tag pass (no Lean): the tags a source tree itself carries, one row per module and per top-level declaration.

Only what is in the source or in a table the index already holds; nothing is invented or classified.

  source-path       each component of the module path, and a paper id when `--paper-id-regex` matches the path
  source-header     `Key: value` lines in the first block comment of a file (before the first command)
  source-attribute  the items of `@[...]` before a declaration: `category X Y` and `AMS n m` get their own keys
                    (`category`, `AMS`), every other attribute is key `attr`
  table:<name>      the status held in the index tables (`status_table`, `modules.status`)

Rows go into the `tags` table of the same SQLite file. Rerunning replaces the rows of the `source-*` sources for the
repository, so the pass is idempotent. The declaration ids are those of the static parser (`_private.<Module>.0.<name>`
for a private declaration), the same ids the index uses.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from . import static_lean

DDL = """
CREATE TABLE IF NOT EXISTS tags (
  repo TEXT NOT NULL, subject_kind TEXT NOT NULL, subject TEXT NOT NULL, module TEXT NOT NULL,
  key TEXT NOT NULL, value TEXT NOT NULL, source TEXT NOT NULL,
  PRIMARY KEY (repo, subject_kind, subject, key, value, source));
CREATE INDEX IF NOT EXISTS tags_key ON tags (repo, key, value);
CREATE INDEX IF NOT EXISTS tags_module ON tags (repo, module);
"""
VALUE_MAX = 300
HEADER_KEY = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?([A-Z][A-Za-z0-9_-]{0,20}(?: [A-Za-z0-9_-]{1,20})?)(?:\*\*)?\s*:\s*(\S.*)$")


def header_fields(text: str) -> list[tuple[str, str]]:
    """`Key: value` lines of the first block comment, if it comes before any command."""
    m = re.match(r"\s*(?:module\s*)?(?:(?:public\s+|meta\s+)*import\s+(?:all\s+)?[\w.]+\s*)*", text)
    body = text[m.end():] if m else text
    m = re.match(r"\s*/-[-!]?(.*?)-/", body, re.S)
    if not m:
        return []
    out = []
    for line in m.group(1).splitlines():
        k = HEADER_KEY.match(line)
        if k and not k.group(2).startswith("="):
            out.append((k.group(1).strip().lower().replace(" ", "_"), re.sub(r"\s+", " ", k.group(2)).strip()[:VALUE_MAX]))
    return out


def _split_top(text: str) -> list[str]:
    items, depth, cur = [], 0, []
    for ch in text:
        if ch in "([{⦃":
            depth += 1
        elif ch in ")]}⦄":
            depth -= 1
        if ch == "," and depth == 0:
            items.append("".join(cur)); cur = []
        else:
            cur.append(ch)
    items.append("".join(cur))
    return [re.sub(r"\s+", " ", i).strip() for i in items if i.strip()]


def attributes(cmd: str) -> list[tuple[str, str]]:
    """The `@[...]` groups at the start of a command, as (key, value) pairs."""
    out, rest = [], cmd.lstrip()
    while rest.startswith("@["):
        depth, i = 0, 1
        while i < len(rest):
            depth += rest[i] == "["
            depth -= rest[i] == "]"
            if depth == 0:
                break
            i += 1
        if i >= len(rest):
            break
        for item in _split_top(rest[2:i]):
            head, _, tail = item.partition(" ")
            if head in ("category", "AMS"):
                out.append((head, tail.strip()))
            else:
                out.append(("attr", item[:VALUE_MAX]))
        rest = rest[i + 1:].lstrip()
    return out


def collect(root: str | Path, repo: str, paper_id_regex: str | None = None) -> tuple[list[tuple], dict]:
    """(rows, stats). A row is (subject_kind, subject, module, key, value, source)."""
    root = Path(root)
    pid = re.compile(paper_id_regex) if paper_id_regex else None
    rows: list[tuple] = []
    stats = {"modules": 0, "declarations": 0, "declarations_with_attributes": 0, "headers_with_fields": 0}
    for path in sorted(root.rglob("*.lean")):
        if ".lake" in path.parts:
            continue
        module = static_lean.module_name(root, path)
        text = path.read_text(encoding="utf-8", errors="replace")
        stats["modules"] += 1
        for part in module.split("."):
            rows.append(("module", module, module, "path_component", part, "source-path"))
        if pid and (m := pid.search(module.replace(".", "/"))):
            rows.append(("module", module, module, "paper_id", m.group(1) if m.groups() else m.group(0), "source-path"))
        fields = header_fields(text)
        stats["headers_with_fields"] += bool(fields)
        for k, v in fields:
            rows.append(("module", module, module, k, v, "source-header"))
        tree = static_lean.Tree(repo)
        tree.add_source(module, text)
        by_line: dict[int, list[str]] = {}
        for r in tree.rows:
            if r["kind"] != "constructor":
                by_line.setdefault(r["line"], []).append(r["name"])
        pending: list[tuple[str, str]] = []
        for line_no, cmd in static_lean.split_commands(static_lean.strip_comments(text)):
            names = by_line.get(line_no)
            attrs = attributes(cmd)
            if cmd.lstrip().startswith("@[") and not names:
                pending += attrs          # the splitter makes the attribute line a command of its own
                continue
            attrs, pending = pending + attrs, []
            if not names:
                continue
            stats["declarations_with_attributes"] += bool(attrs)
            for name in names:
                for k, v in attrs:
                    rows.append(("declaration", name, module, k, v, "source-attribute"))
        stats["declarations"] += sum(len(v) for v in by_line.values())
    return rows, stats


def write(conn: sqlite3.Connection, repo: str, rows: list[tuple], from_tables: bool = True) -> dict:
    conn.executescript(DDL)
    conn.execute("DELETE FROM tags WHERE repo=? AND source LIKE 'source-%'", (repo,))
    conn.executemany("INSERT OR IGNORE INTO tags VALUES (?,?,?,?,?,?,?)", [(repo, *r) for r in rows])
    table_rows = 0
    if from_tables:
        conn.execute("DELETE FROM tags WHERE repo=? AND source LIKE 'table:%'", (repo,))
        mod_of = dict(conn.execute("SELECT decl_id, module FROM nodes WHERE repo=?", (repo,)))
        for decl, status, source in conn.execute("SELECT decl_id, status, source FROM status_table WHERE repo=?", (repo,)).fetchall():
            conn.execute("INSERT OR IGNORE INTO tags VALUES (?,?,?,?,?,?,?)",
                         (repo, "declaration", decl, mod_of.get(decl, ""), "status", status, "table:status_table"))
            table_rows += 1
        for module, status in conn.execute("SELECT module, status FROM modules WHERE repo=? AND status IS NOT NULL", (repo,)).fetchall():
            conn.execute("INSERT OR IGNORE INTO tags VALUES (?,?,?,?,?,?,?)",
                         (repo, "module", module, module, "status", status, "table:modules"))
            table_rows += 1
    conn.commit()
    return {"source_rows": len(rows), "table_rows": table_rows,
            "total": conn.execute("SELECT COUNT(*) FROM tags WHERE repo=?", (repo,)).fetchone()[0]}


def summary(conn: sqlite3.Connection, repo: str) -> list[tuple]:
    return conn.execute("SELECT source, key, COUNT(*), COUNT(DISTINCT value) FROM tags WHERE repo=? GROUP BY source, key "
                        "ORDER BY source, key", (repo,)).fetchall()
