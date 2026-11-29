"""story file -> backgrounds -> voice -> timeline -> parallel render -> mux -> out/<slug>/"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import backgrounds, voice
from .config import QUALITY, Options, frame_size
from .fonts import find_font
from .render import render_shot
from .story import Story, load_story
from .timeline import build_timeline


def _run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {' '.join(cmd[:6])} ...\n{r.stderr[-800:]}")


def build_audio(spoken, timings, total: float, work: Path, music: str | None) -> Path:
    """Narration placed shot by shot, optionally with a quiet looped music bed."""
    parts, chain = [], []
    for i, (sp, tm) in enumerate(zip(spoken, timings)):
        lead_ms = int(tm.lead * 1000)
        parts.append(f"[{i}:a]aformat=sample_rates=44100:channel_layouts=stereo,adelay={lead_ms}|{lead_ms},"
                     f"apad=whole_dur={tm.duration:.4f},atrim=0:{tm.duration:.4f},asetpts=N/SR/TB[a{i}]")
        chain.append(f"[a{i}]")
    parts.append("".join(chain) + f"concat=n={len(spoken)}:v=0:a=1[nar]")
    inputs = []
    for sp in spoken:
        inputs += ["-i", str(sp.path)]
    if music:
        inputs += ["-stream_loop", "-1", "-i", music]
        m = len(spoken)
        parts.append(f"[{m}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=0.12,atrim=0:{total:.4f}[mus]")
        parts.append("[nar][mus]amix=inputs=2:duration=first,volume=2[aout]")
        out_label = "[aout]"
    else:
        out_label = "[nar]"
    script = work / "audio_filter.txt"
    script.write_text(";\n".join(parts), encoding="utf-8")
    wav = work / "audio.wav"
    _run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex_script", str(script),
          "-map", out_label, "-t", f"{total:.4f}", str(wav)])
    return wav


def verify_audio(video: Path) -> dict:
    """Read the finished file back: is there an audio track, and is it actually audible?"""
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                            "stream=codec_name,duration", "-of", "csv=p=0", str(video)], capture_output=True, text=True)
    has_audio = bool(probe.stdout.strip())
    mean_db = None
    if has_audio:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", "volumedetect", "-f", "null", "-"],
                           capture_output=True, text=True)
        m = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", r.stderr)
        if m:
            mean_db = float("-inf") if m.group(1) == "-inf" else float(m.group(1))
    return {"has_audio": has_audio, "mean_db": mean_db, "codec": probe.stdout.strip().split(",")[0] if has_audio else None}


def run(story_path: str | Path, opts: Options, log=print) -> dict:
    t0 = time.time()
    stamp = lambda label: log(f"[{time.time() - t0:6.1f}s] {label}")

    story: Story = load_story(story_path, lang=opts.lang, aspect=opts.aspect)
    q = QUALITY[opts.quality]
    size = frame_size(story.aspect, opts.quality)
    fps = q["fps"]
    font = find_font(story.language)
    font_latin = find_font("en")
    stamp(f"story '{story.title}': {len(story.shots)} shots, {story.language}, {story.aspect}, {size[0]}x{size[1]}@{fps}")

    opts.cache_dir.mkdir(parents=True, exist_ok=True)
    stamp("backgrounds")
    bgs = backgrounds.ensure_backgrounds(story, size, opts.bg, opts.cache_dir, log)
    stamp("voice")
    spoken = voice.synthesize(story, opts.voice, opts.cache_dir, log)
    timings = build_timeline(story, spoken, fps)
    total = sum(t.duration for t in timings)
    stamp(f"timeline: {total:.1f}s of video")

    out_root = opts.out_dir / story.slug
    work = out_root / "_work"
    work.mkdir(parents=True, exist_ok=True)
    thumb_idx = min(1, len(story.shots) - 1)
    jobs = []
    for shot, sp, tm in zip(story.shots, spoken, timings):
        jobs.append(dict(
            index=shot.index, size=size, fps=fps, frames=tm.frames, lead=tm.lead,
            bg=str(bgs[shot.location]["path"]), pose=shot.pose, face=shot.face, framing=shot.framing,
            place=shot.place, camera=shot.camera, hoodie=story.hoodie, overlay=shot.overlay,
            captions=opts.captions, words=[(w, s, e) for w, s, e in sp.words], font=font, font_latin=font_latin,
            phone_label=(shot.overlay or {}).get("label") or ("अनजान नंबर" if story.language == "hi" else "Unknown number"),
            preset=q["preset"], crf=q["crf"], out=str(work / f"shot{shot.index:03d}.mp4"),
            thumb=str(out_root / "thumbnail.png") if shot.index == thumb_idx else None,
            first=shot.index == 0, last=shot.index == len(story.shots) - 1,
        ))
    workers = opts.workers or max(1, min(len(jobs), (os.cpu_count() or 2)))
    stamp(f"rendering {len(jobs)} shots on {workers} worker(s)")
    with ProcessPoolExecutor(max_workers=workers) as ex:
        segs = list(ex.map(render_shot, jobs))

    stamp("audio + mux")
    music = opts.music or story.music
    wav = build_audio(spoken, timings, total, work, music)
    lst = work / "segments.txt"
    lst.write_text("".join(f"file '{Path(s).resolve().as_posix()}'\n" for s in segs), encoding="utf-8")
    final = out_root / f"{story.slug}_{story.language}_{story.aspect.replace(':', 'x')}.mp4"
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav),
          "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-t", f"{total:.4f}", str(final)])

    audio_info = verify_audio(final)
    narration = out_root / f"{story.slug}_{story.language}_narration.mp3"
    _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-b:a", "192k", str(narration)])
    if opts.voice != "silent":
        if not audio_info["has_audio"]:
            raise RuntimeError(f"The finished video has NO audio track: {final}")
        if audio_info["mean_db"] is not None and audio_info["mean_db"] < -50:
            raise RuntimeError(f"The finished video's audio is silent (mean {audio_info['mean_db']} dB): {final}")
    stamp(f"audio check: {audio_info['codec']} track present, mean volume {audio_info['mean_db']} dB "
          f"(narration also saved as {narration.name})")

    meta = {
        "title": story.title, "language": story.language, "aspect": story.aspect, "size": list(size), "fps": fps,
        "duration_seconds": round(total, 2), "render_seconds": round(time.time() - t0, 1),
        "video": str(final), "voice": opts.voice, "narration": str(narration), "audio": audio_info,
        "backgrounds": {k: v["source"] for k, v in bgs.items()},
        "shots": [{"n": s.index + 1, "start": round(t.start, 2), "duration": round(t.duration, 2), "text": s.text}
                  for s, t in zip(story.shots, timings)],
    }
    (out_root / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    stamp(f"done -> {final}")
    return meta
