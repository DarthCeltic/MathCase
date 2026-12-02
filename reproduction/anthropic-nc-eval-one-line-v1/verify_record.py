"""Verify the stored bytes and their relationships without invoking Lean or the network."""
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SOURCE = "ae26842182c09a0154db023ecb736b11e86137632f5e852c0f192e3e1c28316b"
THEOREM = "Nc.eval_one_line"
AXIOMS = {"propext", "Classical.choice", "Quot.sound"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return sha256(value).hexdigest()


def read(name):
    return (ROOT / name).read_bytes()


def main():
    for entry in read("SHA256SUMS").decode("ascii").splitlines():
        expected, name = entry.split("  ", 1)
        require(digest(read(name)) == expected, "manifest mismatch: " + name)
    run = json.loads(read("evidence/lean-run.json"))
    require(run["status"] == "PASS_UPSTREAM_MODULE_EXACT_TARGET_AND_CHANGED_TARGET_REJECTION", "incomplete run")
    require(run["upstream_commit"] == "11b6c7e3c927df2658f513b6b68ea7f8929c62c5", "upstream revision")
    require(run["inputs"]["Nc/LowDegree.lean"]["sha256"] == SOURCE, "actual upstream input")
    for filename in ("Changed.lean", "Exact.lean"):
        require(digest(read(filename)) == run["inputs"][filename]["sha256"], "wrapper input: " + filename)
    require(run["dependencies"]["mathlib"] == "0df444a360eaa60ab8c11dca51a86af692955474", "Mathlib pin")
    outputs = {"exact": "axioms.txt", "changed": "changed-target.txt", "version": "version.txt"}
    for name, filename in outputs.items():
        require(run["runs"][name]["stdout_sha256"] == digest(read("evidence/" + filename)), "output: " + name)
    require([run["runs"][s]["exit_code"] for s in ("version", "module", "exact", "changed")] == [0, 0, 0, 1], "Lean exit codes")
    targets = []
    for point, status, exit_code in ((1, "target_accepted", 0), (0, "target_rejected", 1)):
        packet = read(f"cases/eval-{point}.mathcase.json")
        case = json.loads(packet)
        receipt = json.loads(read(f"evidence/eval-{point}.receipt.json"))
        require(receipt["packet_sha256"] == digest(packet), "case packet binding")
        require(case["theorem_name"] == receipt["theorem_name"] == THEOREM, "named theorem")
        require(digest(case["source"].encode("utf-8")) == receipt["source_sha256"] == SOURCE, "source binding")
        require(digest(case["formal_target"].encode("utf-8")) == receipt["formal_target_sha256"], "target binding")
        require(receipt["status"] == status and receipt["exit_code"] == exit_code, "visitor verdict")
        targets.append(case["formal_target"])
        if point == 1:
            require(receipt["axiom_audit_status"] == "reported" and set(receipt["axiom_names"]) == AXIOMS, "accepted axioms")
        else:
            require(all(token in receipt["stdout"] for token in ("Type mismatch", "eval 1", "eval 0")), "rejection reason")
    require(".eval 1 =" in targets[0] and targets[0].replace(".eval 1 =", ".eval 0 =", 1) == targets[1], "control changed more than the evaluation point")
    print("PASS_SAVED_EXTERNAL_LEAN_REPLAY_RECORD")


if __name__ == "__main__":
    main()
