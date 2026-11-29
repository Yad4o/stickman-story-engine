# stickman-story-engine

Give it **one story file** (written by ChatGPT or Claude), get a finished stickman video: AI-generated backgrounds, voice-over,
captions, camera moves, ready for Shorts. No manual steps in between.

```
story.json -> backgrounds (Cloudflare/Gemini, cached) -> voice (ElevenLabs v3 acting, Edge fallback) -> timeline
           -> frames drawn in parallel -> ffmpeg -> out/<title>/<title>_<lang>_<aspect>.mp4 (+ thumbnail, metadata)
```

Look: a simple 2D stickman (round white head, thick outline, hoodie, 8 expressions, 5 poses) in front of painted backgrounds,
slow pans/zooms, phone-message popups, word-by-word captions. Almost no real animation - that is what makes it fast.

## Install (Windows / Mac / Linux)
1. Python 3.11+ and **ffmpeg** on PATH.
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add your free Cloudflare keys (see [backgrounds](docs/BACKGROUND_GENERATION.md#cloudflare-setup-free)). Never commit `.env`.

## Use
```
python -m storyengine prompt                       # prompt to paste into ChatGPT/Claude with your idea
python -m storyengine validate stories/my.json     # check the file
python -m storyengine check-elevenlabs            # test your ElevenLabs key + credits
python -m storyengine voices                       # pick a voice id/name for .env
python -m storyengine check-cloudflare             # test your free Cloudflare image keys
python -m storyengine check-gemini                 # (optional, paid) test a Gemini key
python -m storyengine run stories/my.json          # vertical by default; language from the file
python -m storyengine run stories/my.json --lang hi --aspect 16:9
python -m storyengine run stories/my.json --quality draft   # half-res, ~5x faster, for a quick look
python -m storyengine run stories/my.json --bg library      # use your own images in assets/library/
python -m storyengine run stories/my.json --music song.mp3  # quiet looped music bed
```
Options: `--lang hi|en`, `--aspect 9:16|16:9` (default 9:16), `--bg auto|cloudflare|gemini|library|placeholder`, `--voice auto|elevenlabs|edge|silent`,
`--quality draft|final`, `--no-captions`, `--workers N`.

Try it without any account: `python -m storyengine run stories/example_bus_en.json --bg placeholder --voice silent --quality draft`

## Status (what has actually been tested)
- Tested: story validation, character/faces/poses, backgrounds fallback and caching, Hindi (Devanagari) and English captions,
  phone/title overlays, camera moves, parallel rendering, ffmpeg mux, 9:16 and 16:9, 37 automated tests.
- Speed measured on one slow core: full 1080x1920 renders at ~2x real time (25 s of video in ~51 s), draft at ~2.5x faster.
  Shots render in parallel, so more cores help almost linearly.
- Confirmed on a real key: Google's free API tier has **no** image quota (`limit: 0`), hence the Cloudflare provider.
- **Not yet tested against the real services** (blocked in the build sandbox): Cloudflare image generation, Edge TTS voices and
  word timings. Code is written from the providers' docs and unit-tested with mocks. Run `check-cloudflare`, then a real `run`.
- Not built yet: sound effects, scene-specific music, more poses. See docs/ROADMAP.md.

Voice and sound problems: [docs/VOICE.md](docs/VOICE.md)

More: [story format](docs/STORY_FORMAT.md) - [backgrounds](docs/BACKGROUND_GENERATION.md) - [asset sources](docs/ASSET_SOURCES.md)
