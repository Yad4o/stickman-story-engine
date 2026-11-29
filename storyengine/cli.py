from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import cloudflare, elevenlabs, gemini
from .config import ROOT, Options, load_env
from .story import StoryError, load_story
from .voice import VoiceError


def main(argv: list[str] | None = None) -> int:
    load_env()
    ap = argparse.ArgumentParser(prog="storyengine", description="Story file in, stickman video out.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="make the video")
    r.add_argument("story", type=Path)
    r.add_argument("--lang", choices=["hi", "en"], help="override the story's language")
    r.add_argument("--aspect", choices=["9:16", "16:9"], help="override the story's aspect (default 9:16)")
    r.add_argument("--bg", choices=["auto", "cloudflare", "gemini", "library", "placeholder"], default="auto",
                   help="auto = Cloudflare, then Gemini, then placeholder")
    r.add_argument("--voice", choices=["auto", "elevenlabs", "edge", "silent"], default="auto",
                   help="auto = ElevenLabs if ELEVENLABS_API_KEY is set, else Edge")
    r.add_argument("--quality", choices=["draft", "final"], default="final")
    r.add_argument("--no-captions", action="store_true")
    r.add_argument("--music", help="path to a music file for a quiet background bed")
    r.add_argument("--out", type=Path, default=ROOT / "out")
    r.add_argument("--workers", type=int, default=0)

    v = sub.add_parser("validate", help="check a story file without rendering")
    v.add_argument("story", type=Path)

    sub.add_parser("check-gemini", help="test whether your Gemini key can generate images (free tier check)")
    sub.add_parser("check-cloudflare", help="test your Cloudflare Workers AI credentials (free image generation)")
    sub.add_parser("check-elevenlabs", help="test your ElevenLabs key and show your credit balance")
    sub.add_parser("voices", help="list the voices on your ElevenLabs account (name, id, language)")
    sub.add_parser("prompt", help="print the prompt to give ChatGPT/Claude so they write the story file")

    a = ap.parse_args(argv)

    if a.cmd in ("check-gemini", "check-cloudflare"):
        res = (gemini if a.cmd == "check-gemini" else cloudflare).check()
        print(("OK: " if res["ok"] else "NOT OK: ") + res["verdict"])
        if not res["ok"]:
            print("detail:", res["detail"])
        return 0 if res["ok"] else 1

    if a.cmd in ("check-elevenlabs", "voices"):
        try:
            if a.cmd == "voices":
                for v in sorted(elevenlabs.list_voices(), key=lambda v: v["name"]):
                    lab = v.get("labels") or {}
                    print(f"{v['name']:30s} {v['voice_id']}  {lab.get('language', '')} {lab.get('accent', '')} {lab.get('descriptive', lab.get('description', ''))}")
            else:
                sub_info = elevenlabs.subscription()
                print(f"OK. plan: {sub_info.get('tier')}, credits used {sub_info.get('character_count')} / {sub_info.get('character_limit')}")
                print(f"model that will be used: {elevenlabs.model_id()}")
            return 0
        except elevenlabs.ElevenError as e:
            print(f"NOT OK ({e.kind}): {e}", file=sys.stderr)
            return 1

    if a.cmd == "prompt":
        print((ROOT / "prompts" / "story_writer.md").read_text(encoding="utf-8"))
        return 0

    try:
        if a.cmd == "validate":
            s = load_story(a.story)
            print(f"OK: '{s.title}' - {len(s.shots)} shots, {len(s.locations)} locations, {s.language}, {s.aspect}")
            chars = sum(len(x.speech) for x in s.shots)
            print(f"voice text: {chars} characters (about {chars} ElevenLabs credits per run on Eleven v3; check your plan)")
            return 0
        from .pipeline import run
        opts = Options(lang=a.lang, aspect=a.aspect, bg=a.bg, voice=a.voice, quality=a.quality,
                       captions=not a.no_captions, out_dir=a.out, workers=a.workers, music=a.music)
        run(a.story, opts)
        return 0
    except (VoiceError, RuntimeError) as e:
        print(f"Run failed: {e}", file=sys.stderr)
        return 1
    except StoryError as e:
        print("Story file problems:", file=sys.stderr)
        for p in e.problems:
            print(" -", p, file=sys.stderr)
        return 2
