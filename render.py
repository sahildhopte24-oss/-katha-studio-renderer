#!/usr/bin/env python3
"""Katha Studio multi-scene renderer.
Uses one separate narration file as the master clock. Video clip audio is ignored.
Optional assets/scenes.json controls scene order and relative durations.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
OUTPUT = ROOT / "output"
WORK = OUTPUT / "segments"
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}


def run(cmd):
    subprocess.run(cmd, check=True)


def duration_of(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ], text=True).strip()
    value = float(result)
    if value <= 0:
        raise ValueError(f"Invalid duration for {path}: {value}")
    return value


def load_plan(video_files):
    plan_file = ASSETS / "scenes.json"
    if plan_file.exists():
        data = json.loads(plan_file.read_text(encoding="utf-8"))
        entries = data.get("scenes", [])
        if not entries:
            raise ValueError("assets/scenes.json must contain a non-empty 'scenes' array.")
        plan = []
        for entry in entries:
            name = entry.get("file")
            path = ASSETS / name
            if path.parent.resolve() != ASSETS.resolve() or not path.is_file():
                raise ValueError(f"Scene file not found directly inside assets/: {name}")
            if path.suffix.lower() not in VIDEO_EXTS:
                raise ValueError(f"Unsupported scene video: {name}")
            weight = float(entry.get("duration", entry.get("weight", 1)))
            if weight <= 0:
                raise ValueError(f"Scene duration/weight must be positive: {name}")
            plan.append((path, weight))
        return plan
    # Without a plan, use every uploaded video in filename order and give each equal time.
    return [(p, 1.0) for p in video_files]


def main():
    if not ASSETS.is_dir():
        raise SystemExit("Missing assets/ folder. Create it and upload your media there.")
    videos = sorted(p for p in ASSETS.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
    audios = sorted(p for p in ASSETS.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS)
    if not videos:
        raise SystemExit("No visual clips found. Upload MP4/MOV/MKV/WEBM files into assets/.")
    if len(audios) != 1:
        raise SystemExit(f"Expected exactly one separate narration audio file in assets/, found {len(audios)}.")
    narration = audios[0]
    total = duration_of(narration)
    plan = load_plan(videos)
    weight_sum = sum(weight for _, weight in plan)
    OUTPUT.mkdir(exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)

    # Allocate the narration duration across scenes according to blueprint weights.
    durations = [total * weight / weight_sum for _, weight in plan]
    durations[-1] += total - sum(durations)  # eliminate floating-point drift
    segment_paths = []

    for index, ((clip, _), seconds) in enumerate(zip(plan, durations), start=1):
        segment = WORK / f"segment_{index:02d}.mp4"
        print(f"Scene {index}: {clip.name} -> {seconds:.2f}s")
        # Loop each visual as needed; strip its embedded audio completely.
        run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-stream_loop", "-1", "-i", str(clip),
            "-t", f"{seconds:.4f}", "-an",
            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(segment)
        ])
        segment_paths.append(segment)

    concat_file = WORK / "concat.txt"
    concat_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in segment_paths), encoding="utf-8")
    silent_video = WORK / "visual_track.mp4"
    run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c", "copy", str(silent_video)
    ])

    final = OUTPUT / "KathaStudio_Short.mp4"
    run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(silent_video), "-i", str(narration),
        "-map", "0:v:0", "-map", "1:a:0", "-t", f"{total:.4f}",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", str(final)
    ])
    print(f"SUCCESS: {final.name}; narration={total:.2f}s; scenes={len(plan)}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(f"FFmpeg command failed with exit code {exc.returncode}", file=sys.stderr)
        raise
