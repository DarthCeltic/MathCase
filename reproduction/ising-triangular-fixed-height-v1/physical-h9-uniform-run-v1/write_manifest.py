"""Write the exact Git/public-package allowlist manifest."""
from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parent
FILES = [
    "README.md", "verify_counts.py", "check_h9_control.py",
    "exhaustive_3x8.py", "counts.json", "height-nine-sweep.json",
    "damaged-counts.json", "exhaustive-3x8.json",
    "physical_h9_20_548_550.cpp", "physical-rows-lf.jsonl",
    "damaged-rows.jsonl", "receipt.json", "verification.json",
    "timeout-record.json", "write_manifest.py",
]
lines = []
for rel in sorted(FILES):
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"missing allowlisted file: {rel}")
    lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {rel}")
(ROOT / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"wrote {len(lines)} entries")
