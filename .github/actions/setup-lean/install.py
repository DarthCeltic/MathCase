"""Install the authenticated x64 Lean release for the GitHub Actions runner."""

import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile


VERSION = "4.33.1"
COMMIT = "819816b2e0a3bf405af45ae5c7af2491d8f5bee6"
ARCHIVES = {
    "Linux": ("linux.tar.zst", "890afd185370f85666025b883914ab4f4b339136f8c96167b69cfb62aecaf235"),
    "Windows": ("windows.zip", "c39360867edfff6b090f20c16e18581c969ce839b71e813d76022ec04ec73e4d"),
}


def main():
    system = os.environ["RUNNER_OS"]
    if system not in ARCHIVES or os.environ["RUNNER_ARCH"] != "X64":
        raise SystemExit("This action requires an x64 Linux or Windows runner")
    suffix, expected = ARCHIVES[system]
    filename = f"lean-{VERSION}-{suffix}"
    runner_temp = Path(os.environ["RUNNER_TEMP"])
    cache = runner_temp / "mathcase-lean-archive"
    cache.mkdir(exist_ok=True)
    archive = cache / filename
    if not archive.is_file():
        url = f"https://github.com/leanprover/lean4/releases/download/v{VERSION}/{filename}"
        with tempfile.TemporaryDirectory(dir=cache) as staging:
            download = Path(staging) / filename
            subprocess.run(
                ["curl", "--fail", "--location", "--retry", "3", "--silent", "--show-error",
                 "--output", str(download), url],
                check=True,
            )
            download.replace(archive)
    with archive.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise SystemExit(f"Unexpected SHA-256 for {filename}: {actual}")

    destination = Path(tempfile.mkdtemp(prefix="mathcase-lean-", dir=runner_temp))
    if system == "Windows":
        with zipfile.ZipFile(archive) as release:
            release.extractall(destination)
    else:
        subprocess.run(["tar", "--zstd", "-xf", str(archive), "-C", str(destination)], check=True)
    bin_dir = destination / f"lean-{VERSION}-{system.lower()}" / "bin"
    compiler = bin_dir / ("lean.exe" if system == "Windows" else "lean")
    version = subprocess.check_output([str(compiler), "--version"], text=True).strip()
    if not version.startswith(f"Lean (version {VERSION},") or f"commit {COMMIT}," not in version:
        raise SystemExit(f"Unexpected Lean build: {version}")
    print(f"{filename} SHA-256 {actual}\n{version}")
    with Path(os.environ["GITHUB_PATH"]).open("a", encoding="utf-8") as path_file:
        print(bin_dir, file=path_file)


if __name__ == "__main__":
    main()
