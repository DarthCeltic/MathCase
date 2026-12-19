"""Build a clearly labeled silent sequence from real, saved browser captures.

This is a still-capture edit for recording preparation, not an uncut screen
recording and not new provider/checker execution. No files are uploaded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    manifest_path = args.manifest.resolve(strict=True)
    specification = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.parent
    scenes = specification["scenes"]
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("at least one actual browser capture is required")
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("use the installed ffmpeg/ffprobe; this script installs nothing")
    entries, inputs, duration = ["ffconcat version 1.0"], [], 0.0
    last_path = None
    for scene in scenes:
        path = (root / scene["file"]).resolve(strict=True)
        path.relative_to(root)
        seconds = float(scene["seconds"])
        if not 1 <= seconds <= 45 or path.suffix.lower() not in {".jpg", ".png"}:
            raise ValueError("scene duration or capture type is unsupported")
        if "'" in str(path):
            raise ValueError("capture paths must not contain apostrophes")
        entries += ["file '" + path.as_posix() + "'", f"duration {seconds}"]
        inputs.append({**scene, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        duration += seconds
        last_path = path
    if duration >= 180:
        raise ValueError("the private preview must stay below three minutes")
    entries.append("file '" + last_path.as_posix() + "'")
    concat_path = root / "silent-preview.ffconcat"
    concat_path.write_text("\n".join(entries) + "\n", encoding="utf-8")
    video = root / "mathcase-private-saved-capture-preview.mp4"
    label = "Saved case replay | still captures from the real app"
    font = "C\\:/Windows/Fonts/segoeui.ttf"
    filters = ("scale=1920:1080:force_original_aspect_ratio=decrease,"
               "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
               "drawbox=x=0:y=0:w=iw:h=48:color=black@0.85:t=fill,"
               f"drawtext=fontfile='{font}':text='{label}':fontcolor=white:fontsize=25:x=(w-tw)/2:y=10")
    completed = subprocess.run([ffmpeg, "-hide_banner", "-nostdin", "-n", "-f", "concat", "-safe", "0", "-i", str(concat_path),
                                "-vf", filters, "-r", "30", "-t", str(duration), "-c:v", "libx264", "-preset", "veryfast",
                                "-crf", "20", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(video)], capture_output=True)
    (root / "ffmpeg.stderr.txt").write_bytes(completed.stderr)
    if completed.returncode:
        raise RuntimeError("ffmpeg failed; see the retained local stderr")
    metadata = json.loads(subprocess.check_output([ffprobe, "-v", "error", "-show_entries", "stream=codec_name,codec_type,width,height,r_frame_rate:format=duration", "-of", "json", str(video)]))
    receipt = {"schema_version": "mathcase-private-capture-edit-v1", "origin": "REAL_BROWSER_STILL_CAPTURES",
               "uncut_screen_recording": False, "provider_calls": 0, "checker_calls": 0,
               "candidate": specification.get("candidate"), "scenes": inputs, "media": metadata,
               "video_sha256": hashlib.sha256(video.read_bytes()).hexdigest(), "video_bytes": video.stat().st_size,
               "narration": "OWNER_RECORDING_PENDING", "public_release": "NOT_AUTHORIZED"}
    (root / "silent-preview-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"video": str(video), "duration": metadata["format"]["duration"], "sha256": receipt["video_sha256"]}))


if __name__ == "__main__":
    main()
