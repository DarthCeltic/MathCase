"""Approximate static parser: `.lean` source -> the same row schema, fidelity "static".

This is a text parser, not Lean. It never sees elaboration, so every row is a best guess; the loader never lets a
static row overwrite a kernel row. What it could not resolve is counted in the footer of its output.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import schema

PARSER_VERSION = "declindex-static-v1"
SIG_MAX = 400
DECL_KEYWORDS = {"theorem": "theorem", "lemma": "theorem", "def": "def", "abbrev": "def", "instance": "def",
                 "axiom": "axiom", "opaque": "opaque", "inductive": "inductive", "structure": "inductive",
                 "class": "inductive", "example": None}
COMMANDS = ("namespace", "section", "end", "open", "variable", "universe", "mutual", "attribute", "set_option",
            "macro", "macro_rules", "syntax", "notation", "infix", "infixl", "infixr", "prefix", "postfix", "elab",
            "elab_rules", "declare_syntax_cat", "initialize", "builtin_initialize", "deriving", "export", "import",
            "local", "scoped", "noncomputable", "private", "protected", "unsafe", "partial", "nonrec", "public",
            "meta", "module", "run_cmd", "#eval", "#check", "#print", "#reduce", "#guard", "#guard_msgs", "#exit",
            *DECL_KEYWORDS)
START = re.compile(r"^\s*(?:@\[|(?:%s)(?![\w'!?]))" % "|".join(re.escape(c) for c in COMMANDS))
TOKEN = re.compile(r"[^\W\d][\w'!?]*(?:\.[^\W\d][\w'!?]*)*")
FLAG_NATIVE = {"native_decide": "native_decide", "bv_decide": "bv_decide"}


def strip_comments(text: str) -> str:
    """Remove `--` and nested `/- -/` comments and blank out string literals; keep every newline."""
    out, i, n, depth = [], 0, len(text), 0
    while i < n:
        two = text[i:i + 2]
        if depth:
            if two == "/-":
                depth += 1; i += 2
            elif two == "-/":
                depth -= 1; i += 2
            else:
                out.append("\n" if text[i] == "\n" else " "); i += 1
        elif two == "/-":
            depth = 1; i += 2
        elif two == "--":
            while i < n and text[i] != "\n":
                i += 1
        elif text[i] == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
                if i <= n and i > 0 and text[i - 1] == "\n":
                    out.append("\n")
            i += 1
            out.append('""')
        else:
            out.append(text[i]); i += 1
    return "".join(out)


def split_commands(clean: str) -> list[tuple[int, str]]:
    """Group lines into commands: a new one starts at a command keyword whose indent is <= the current command's."""
    commands: list[tuple[int, list[str]]] = []
    indent0 = 0
    for number, line in enumerate(clean.splitlines(), 1):
        if not line.strip():
            if commands:
                commands[-1][1].append(line)
            continue
        indent = len(line) - len(line.lstrip())
        opener = bool(commands) and re.match(r"\s*(mutual|namespace|section|end)\b", commands[-1][1][0]) is not None
        if START.match(line) and (not commands or indent <= indent0 or opener):
            commands.append((number, [line])); indent0 = indent
        elif commands:
            commands[-1][1].append(line)
    return [(n, "\n".join(lines)) for n, lines in commands]


def _strip_attrs(text: str) -> str:
    """Remove leading `@[...]` attribute blocks (nested brackets allowed)."""
    text = text.lstrip()
    while text.startswith("@["):
        depth, i = 0, 1                      # index 1 is the opening bracket
        while i < len(text):
            depth += text[i] == "["
            depth -= text[i] == "]"
            i += 1
            if depth == 0:
                break
        text = text[i:].lstrip()
    return text


def _signature_end(text: str) -> int:
    """Index of the first top-level `:=`, ` where`, or line-leading `|` (the body boundary)."""
    depth, i = 0, 0
    while i < len(text):
        ch = text[i]
        if ch in "([{⟨⦃":
            depth += 1
        elif ch in ")]}⟩⦄":
            depth -= 1
        elif depth <= 0 and text.startswith(":=", i):
            return i
        elif depth <= 0 and re.match(r"\bwhere\b", text[i:i + 6]) and (i == 0 or not text[i - 1].isalnum()):
            return i
        elif depth <= 0 and ch == "|" and text[:i].rsplit("\n", 1)[-1].strip() == "" and "\n" in text[:i]:
            return i
        i += 1
    return len(text)


class Tree:
    def __init__(self, repo: str):
        self.repo = repo
        self.rows: list[dict] = []
        self.modules: dict[str, list[str]] = {}
        self.stats = {"files": 0, "commands": 0, "anonymous_instances_skipped": 0, "examples_skipped": 0,
                      "variable_commands_not_applied": 0, "notation_or_macro_commands_skipped": 0,
                      "where_helpers_not_emitted": 0, "structure_projections_not_emitted": 0,
                      "refs_resolved": 0, "tokens_not_resolved_in_tree": 0}

    def add_source(self, module: str, text: str) -> None:
        self.stats["files"] += 1
        clean = strip_comments(text)
        imports = [m.group(1) for m in re.finditer(r"^\s*(?:public\s+|meta\s+)*import\s+(?:all\s+)?([\w.]+)", clean, re.M)]
        self.modules[module] = imports
        scopes: list[dict] = []
        pending_open: list[str] = []
        for line_no, cmd in split_commands(clean):
            self.stats["commands"] += 1
            body = _strip_attrs(cmd)
            mods = set()
            while True:
                m = re.match(r"(private|protected|noncomputable|unsafe|partial|nonrec|public|meta|local|scoped)\s+", body)
                if not m:
                    break
                mods.add(m.group(1)); body = _strip_attrs(body[m.end():])
            word_m = re.match(r"(class\s+inductive|[#\w]+)", body)
            word = word_m.group(1).replace("class inductive", "inductive") if word_m else ""
            ns = [p for s in scopes for p in s.get("ns", [])]
            opens = [o for s in scopes for o in s.get("open", [])] + pending_open
            if word == "namespace":
                parts = body.split()[1].split(".")
                scopes.append({"ns": parts, "open": []})
            elif word == "section":
                scopes.append({"ns": [], "open": []})
            elif word == "mutual":
                scopes.append({"ns": [], "open": [], "mutual": True})
            elif word == "end":
                if scopes:
                    scopes.pop()
            elif word == "open":
                names = re.findall(r"[\w.]+", re.sub(r"\([^)]*\)|\bhiding\b.*|\bin\b", " ", body[4:].split("\n")[0]))
                names = [n for n in names if n != "renaming"]
                if re.search(r"\bin\s*$", cmd.split("\n")[0]) or re.search(r"\bin\b", body.split("\n")[0]):
                    pending_open = names
                    continue
                if scopes:
                    scopes[-1]["open"].extend(names)
                else:
                    scopes.append({"ns": [], "open": names})
            elif word == "variable":
                self.stats["variable_commands_not_applied"] += 1
            elif word in DECL_KEYWORDS:
                kind = DECL_KEYWORDS[word]
                if kind is None:
                    self.stats["examples_skipped"] += 1
                else:
                    self._declaration(module, line_no, word, kind, body, mods, ns, opens)
            elif word in ("notation", "macro", "syntax", "infix", "infixl", "infixr", "prefix", "postfix", "elab",
                          "macro_rules", "elab_rules", "declare_syntax_cat"):
                self.stats["notation_or_macro_commands_skipped"] += 1
            pending_open = []

    def _declaration(self, module, line_no, word, kind, body, mods, ns, opens):
        rest = re.sub(r"^class\s+inductive\b|^\w+", "", body, count=1).lstrip()
        if word == "instance":
            rest = re.sub(r"^\(priority\s*:=[^)]*\)\s*", "", rest)
            if not rest or rest[0] in ":([{⦃":
                self.stats["anonymous_instances_skipped"] += 1
                return
        m = re.match(r"([^\s:(\[{⦃]+)", rest)
        if not m:
            return
        raw = re.sub(r"\.\{[^}]*\}$", "", m.group(1))
        full = raw[len("_root_."):] if raw.startswith("_root_.") else ".".join([*ns, raw])
        decl_id = f"_private.{module}.0.{full}" if "private" in mods else full
        end = _signature_end(rest)
        sig = re.sub(r"\s+", " ", rest[m.end():end]).strip()
        sig_text, body_text = rest[:end], rest[end:]
        row = {"record": "decl", "name": decl_id, "module": module, "kind": kind, "line": line_no,
               "type_sig": sig[:SIG_MAX], "is_private": "private" in mods, "ns": ns, "opens": opens,
               "_sig": sig_text, "_body": body_text, "is_auxiliary": False, "aux_parent": None}
        self.rows.append(row)
        if kind == "inductive":
            ctor_names = [c for c in re.findall(r"(?m)^\s*\|\s*([^\s:(\[{⦃]+)", body_text)]
            custom = re.search(r"([A-Za-z_][\w']*)\s*::", body_text)
            if word in ("structure", "class"):
                ctor_names = [custom.group(1) if custom else "mk"]
                self.stats["structure_projections_not_emitted"] += 1
            for c in ctor_names:
                self.rows.append({"record": "decl", "name": f"{decl_id}.{c}", "module": module, "kind": "constructor",
                                  "line": line_no, "type_sig": "", "is_private": "private" in mods, "ns": ns,
                                  "opens": opens, "_sig": "", "_body": "", "is_auxiliary": False, "aux_parent": None})
        self.stats["where_helpers_not_emitted"] += len(re.findall(r"(?m)^\s+where\b|^\s*where\b", body_text))

    def finish(self) -> list[dict]:
        """Resolve references, derive flags and closures, and return the JSONL records (header first)."""
        kept: dict[str, dict] = {}
        for r in self.rows:
            if r["name"] in kept:                      # same decl_id from another file: keep the first, record the rest
                kept[r["name"]].setdefault("also_in_modules", []).append(r["module"])
                self.stats["duplicate_decl_ids_dropped"] = self.stats.get("duplicate_decl_ids_dropped", 0) + 1
            else:
                kept[r["name"]] = r
        self.rows = list(kept.values())
        ids = set(kept)
        self._namespaces = {n.rsplit(".", i)[0] for n in ids for i in range(1, n.count(".") + 1)}   # every namespace that holds something
        inductives = frozenset(r["name"] for r in self.rows if r["kind"] == "inductive")
        for r in self.rows:
            r["type_refs"] = self._resolve(r["_sig"], r, ids)
            r["proof_refs"] = self._resolve(r["_body"], r, ids)
            tokens = set(TOKEN.findall(r["_sig"] + " " + r["_body"]))
            r["uses_decide"] = bool(tokens & {"decide", "of_decide_eq_true", "Decidable.decide"})
            r["_native_direct"] = next((v for k, v in FLAG_NATIVE.items() if k in tokens), None)
            r["_sorry_direct"] = "sorry" in tokens
            if r["kind"] != "constructor":
                parent = schema.aux_parent(r["name"], inductives)
                r["aux_parent"], r["is_auxiliary"] = parent, parent is not None
        by_id = {r["name"]: r for r in self.rows}
        axioms_cache: dict[str, tuple] = {}

        def closure(name: str, trail: tuple = ()) -> tuple:
            if name in axioms_cache:
                return axioms_cache[name]
            if name in trail:
                return (frozenset(), None, False)
            r = by_id[name]
            axs = {name} if r["kind"] == "axiom" else set()
            native, sorry = r["_native_direct"], r["_sorry_direct"]
            for dst in {*r["type_refs"], *r["proof_refs"]}:
                if dst in by_id and dst != name:
                    a, n, s = closure(dst, (*trail, name))
                    axs |= a; native = native or n; sorry = sorry or s
            axioms_cache[name] = (frozenset(axs), native, sorry)
            return axioms_cache[name]

        out: list[dict] = []
        for r in self.rows:
            axs, native, sorry = closure(r["name"])
            axioms = set(axs)
            if sorry:
                axioms.add(schema.SORRY_AXIOM)
            if native:
                axioms.add(f"{r['name']}._native.{native}.ax_static")
            out.append({k: v for k, v in r.items() if not k.startswith("_") and k not in ("ns", "opens")} | {
                "axioms": sorted(axioms), "uses_native_decide": bool(native), "native_tactic": native,
                "uses_sorry": bool(sorry)})
        header = {"record": "header", "schema": "declindex-static-v1", "fidelity": schema.FIDELITY_STATIC,
                  "repo": self.repo, "parser_version": PARSER_VERSION,
                  "note": "approximate text parse; axioms are closures over resolved in-tree references only"}
        mods = [{"record": "module", "module": m, "imports": i} for m, i in sorted(self.modules.items())]
        footer = {"record": "footer", "decl_count": len(out), **self.stats}
        return [header, *mods, *out, footer]

    def _opened_namespaces(self, ns: list[str], opens: list[str], prefixes: list[str]) -> list[str]:
        """Absolute namespaces that `open` commands name. An `open X` is read like Lean reads it: X may be relative to
        the enclosing namespaces (`open Foo` inside `namespace A.B` means `A.Foo` or `A.B.Foo`) or to a
        namespace opened before it. Only namespaces that hold at least one declaration in the tree are kept."""
        out: list[str] = []
        for o in opens:
            cands = [f"{p}.{o}" if p else o for p in prefixes] + [f"{q}.{o}" for q in out]
            out += [c for c in cands if c in self._namespaces and c not in out]
        return out

    def _resolve(self, text: str, row: dict, ids: set) -> list[str]:
        found: set[str] = set()
        ns, opens, module = row["ns"], row["opens"], row["module"]
        prefixes = [".".join(ns[:i]) for i in range(len(ns), -1, -1)]
        opened = self._opened_namespaces(ns, opens, prefixes)
        for token in TOKEN.findall(text):
            parts = token.split(".")
            hit = None
            for take in range(len(parts), 0, -1):
                base = ".".join(parts[:take])
                # Lean looks in the enclosing namespaces first (public, then this module's private names), then in opened ones
                cands = []
                for c in [f"{p}.{base}" if p else base for p in prefixes] + [f"{o}.{base}" for o in opened]:
                    cands += [c, f"_private.{module}.0.{c}"]
                hit = next((c for c in cands if c in ids), None)
                if hit:
                    break
            if hit:
                found.add(hit); self.stats["refs_resolved"] += 1
            else:
                self.stats["tokens_not_resolved_in_tree"] += 1
        found.discard(row["name"])
        return sorted(found)


def module_name(root: Path, path: Path) -> str:
    return ".".join(path.relative_to(root).with_suffix("").parts)


def parse_tree(root: str | Path, repo: str, exclude: tuple[str, ...] = ()) -> list[dict]:
    """Parse every .lean file under `root` (the `.lake` folder is skipped). `exclude` lists paths relative to the
    root, with forward slashes, that are left out and counted in the footer."""
    root = Path(root)
    tree = Tree(repo)
    skip = set(exclude)
    tree.stats["files_excluded"] = 0
    for path in sorted(root.rglob("*.lean")):
        if ".lake" in path.parts:
            continue
        if path.relative_to(root).as_posix() in skip:
            tree.stats["files_excluded"] += 1
            continue
        tree.add_source(module_name(root, path), path.read_text(encoding="utf-8", errors="replace"))
    return tree.finish()


def write_jsonl(records: list[dict], out: str | Path) -> None:
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
