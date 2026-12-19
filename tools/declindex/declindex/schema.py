"""Schema, rule tables and helpers shared by the loader, the static parser and the export.

Everything that interprets a kernel fact lives here, so a rule can change without
re-running the dumper (the dump stores raw axiom lists and raw referenced names).
"""
from __future__ import annotations

SCHEMA_VERSION = "declindex-sqlite-v1"
DUMP_SCHEMA = "declindex-dump-v1"

NODE_KINDS = ("theorem", "def", "axiom", "inductive", "opaque", "constructor", "recursor", "quot")
EDGE_KINDS = ("type_ref", "proof_ref", "module_import", "taxonomy_bridge")
FIDELITY_KERNEL = "kernel_olean"
FIDELITY_STATIC = "static"
STATUS_VALUES = ("proved", "open", "conditional", "barrier", "refuted")

# Names whose presence in a constant's axiom list means a compiler-trusting proof.
# Older toolchains use these two axioms; v4.35 instead adds a per-use axiom whose name has a
# `_native` component (`<decl>._native.native_decide.ax_<n>`, `<decl>._native.bv_decide.ax_<n>`).
LEGACY_NATIVE_AXIOMS = frozenset({"Lean.ofReduceBool", "Lean.trustCompiler"})
NATIVE_COMPONENT = "_native"
SORRY_AXIOM = "sorryAx"
DECIDE_MARKERS = frozenset({"of_decide_eq_true", "Decidable.decide"})

# Generated helpers of an inductive type `T`: `T.<suffix>` with `T` an inductive in the same set.
INDUCTIVE_HELPER_SUFFIXES = frozenset({
    "rec", "recOn", "casesOn", "brecOn", "binductionOn", "below", "ibelow", "noConfusionType",
    "noConfusion", "sizeOf_spec", "injEq", "inj", "mk.injEq", "mk.inj",
    "ctorIdx", "ctorElim", "ctorElimType", "ofNat_ctorIdx", "brecOn.eq",
})

# Generated helpers of a constructor `T.c`: `T.c.<suffix>` with `T.c` a constructor in the same set.
CONSTRUCTOR_HELPER_SUFFIXES = frozenset({"noConfusion", "inj", "injEq", "elim", "sizeOf_spec"})


def name_components(name: str) -> list[str]:
    """Split a dotted Lean name; a private-name prefix `_private.<Mod>.0.` is kept as one head."""
    return name.split(".")


def native_axioms(axioms: list[str]) -> list[str]:
    return [a for a in axioms if a in LEGACY_NATIVE_AXIOMS or NATIVE_COMPONENT in name_components(a)]


def native_tactic(axioms: list[str]) -> str | None:
    """Which tactic produced the native axiom, when the name says so (v4.35 naming)."""
    for a in native_axioms(axioms):
        parts = name_components(a)
        if NATIVE_COMPONENT in parts:
            i = parts.index(NATIVE_COMPONENT)
            if i + 1 < len(parts):
                return parts[i + 1]
        return "legacy"
    return None


def uses_native_decide(axioms: list[str]) -> bool:
    return bool(native_axioms(axioms))


def uses_sorry(axioms: list[str]) -> bool:
    return SORRY_AXIOM in axioms


def uses_decide(refs: list[str]) -> bool:
    return any(r in DECIDE_MARKERS for r in refs)


def private_user_name(name: str) -> str:
    """`_private.A.B.0.foo.bar` -> `foo.bar`; other names unchanged."""
    if not name.startswith("_private."):
        return name
    parts = name.split(".")
    for i, part in enumerate(parts):
        if part == "0" and i >= 2:
            return ".".join(parts[i + 1:]) or name
    return name


def _is_internal_component(part: str) -> bool:
    if part.startswith("_"):
        return True
    for stem in ("match_", "proof_", "eq_", "rec_", "fun_", "spec_", "hcongr_"):
        # `match_1`, and `match_1_1` for a match inside a match
        if part.startswith(stem) and all(p.isdigit() for p in part[len(stem):].split("_")):
            return True
    return part in {"sunfold", "eq_def", "eq_unfold", "sizeOf_spec", "congr_simp"}


def aux_parent(name: str, known_inductives: frozenset[str] = frozenset(),
               known_constructors: frozenset[str] = frozenset()) -> str | None:
    """Return the declaration an auxiliary constant belongs to, or None when it is not auxiliary.

    Rule (name based, so it works without loaded environment extensions): the parent is the longest
    prefix before the first internal component of the user-visible name; a helper of an inductive type
    (`T.casesOn`, ...) belongs to `T`. Constructors are not auxiliary.
    """
    user = private_user_name(name)
    prefix = name[: len(name) - len(user)] if user != name else ""
    parts = user.split(".")
    for i, part in enumerate(parts):
        if i > 0 and _is_internal_component(part):
            return prefix + ".".join(parts[:i])
    for i in range(1, len(parts)):
        head = prefix + ".".join(parts[:i])
        tail = ".".join(parts[i:])
        if head in known_inductives and tail in INDUCTIVE_HELPER_SUFFIXES:
            return head
        if head in known_constructors and tail in CONSTRUCTOR_HELPER_SUFFIXES:
            return head
    return None


DDL = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources (
  source_id INTEGER PRIMARY KEY, repo TEXT NOT NULL, fidelity TEXT NOT NULL, lean_version TEXT,
  lean_githash TEXT, file_sha256 TEXT NOT NULL, row_count INTEGER NOT NULL, note TEXT);
CREATE TABLE IF NOT EXISTS nodes (
  repo TEXT NOT NULL, decl_id TEXT NOT NULL, display_name TEXT NOT NULL, module TEXT NOT NULL,
  kind TEXT, fidelity TEXT NOT NULL, status TEXT, status_source TEXT,
  axioms_used TEXT, axioms_complete INTEGER NOT NULL,
  uses_decide INTEGER, uses_native_decide INTEGER, native_tactic TEXT, uses_sorry INTEGER,
  type_sig TEXT, type_sig_len INTEGER, type_sig_form TEXT, type_sig_static TEXT, has_value INTEGER, ind_block TEXT, is_auxiliary INTEGER NOT NULL DEFAULT 0, aux_parent TEXT,
  is_private INTEGER NOT NULL DEFAULT 0, is_unsafe INTEGER, is_partial INTEGER,
  extern_attr INTEGER, implemented_by TEXT, in_degree INTEGER, out_degree INTEGER, source_id INTEGER,
  PRIMARY KEY (repo, decl_id));
CREATE TABLE IF NOT EXISTS modules (
  repo TEXT NOT NULL, module TEXT NOT NULL, fidelity TEXT NOT NULL, lean_version TEXT, source_id INTEGER,
  status TEXT, status_source TEXT, is_module INTEGER, bodies_loaded INTEGER, PRIMARY KEY (repo, module));
CREATE TABLE IF NOT EXISTS edges (
  repo TEXT NOT NULL, src TEXT NOT NULL, src_type TEXT NOT NULL, dst TEXT NOT NULL, dst_type TEXT NOT NULL,
  kind TEXT NOT NULL, dst_in_repo INTEGER NOT NULL DEFAULT 0, fidelity TEXT NOT NULL, detail TEXT,
  PRIMARY KEY (repo, src, dst, kind, src_type, dst_type));
CREATE TABLE IF NOT EXISTS status_table (
  repo TEXT NOT NULL, decl_id TEXT NOT NULL, status TEXT NOT NULL, source TEXT NOT NULL,
  PRIMARY KEY (repo, decl_id));
CREATE TABLE IF NOT EXISTS notes (
  repo TEXT NOT NULL, decl_id TEXT NOT NULL, note TEXT NOT NULL, source TEXT NOT NULL, PRIMARY KEY (repo, decl_id, note));
CREATE TABLE IF NOT EXISTS repeated_decls (
  repo TEXT NOT NULL, decl_id TEXT NOT NULL, module TEXT NOT NULL, source_id INTEGER NOT NULL,
  PRIMARY KEY (repo, decl_id, module));
CREATE TABLE IF NOT EXISTS kind_disagreements (
  repo TEXT NOT NULL, decl_id TEXT NOT NULL, kernel_kind TEXT NOT NULL, static_kind TEXT NOT NULL,
  kernel_has_value INTEGER, severity TEXT NOT NULL, note TEXT NOT NULL, PRIMARY KEY (repo, decl_id));
CREATE INDEX IF NOT EXISTS edges_dst ON edges (repo, dst, kind);
CREATE INDEX IF NOT EXISTS nodes_module ON nodes (repo, module);
"""


CACHE_DDL = """
CREATE TABLE IF NOT EXISTS cache (
  repo TEXT NOT NULL, module TEXT NOT NULL, batch TEXT NOT NULL, status TEXT NOT NULL,
  batch_size INTEGER NOT NULL, exit_code INTEGER, secs REAL, peak_private_bytes INTEGER,
  c_free_start_mib INTEGER, c_free_low_mib INTEGER, avail_low_bytes INTEGER, stopped TEXT, note TEXT,
  PRIMARY KEY (repo, module, batch));
"""
DDL += CACHE_DDL


def kind_disagreement(kernel_kind: str, static_kind: str) -> tuple[str, str] | None:
    """Compare the kernel's kind with the static parser's reading of the same name; None when they agree.

    `error` means the static parser sees a body that the kernel row says is absent (a theorem or def that the
    kernel reports as an axiom): the typical symptom of proof bodies not being loaded.
    """
    if kernel_kind == static_kind:
        return None
    if kernel_kind == "axiom" and static_kind in ("theorem", "def"):
        return ("error", "kernel reports an axiom where the source has a %s; proof bodies may not be loaded" % static_kind)
    if kernel_kind == "opaque" and static_kind == "def":
        return ("info", "partial or implemented_by definitions are opaque to the kernel")
    return ("warn", "kernel kind %s, source reads %s" % (kernel_kind, static_kind))
