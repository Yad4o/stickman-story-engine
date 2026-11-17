# stickman-story-engine

Give it **one story file** (written by ChatGPT or Claude), get a finished stickman video: AI-generated backgrounds, voice-over,
captions, camera moves, ready for Shorts. No manual steps in between.

```
story.json -> backgrounds (Gemini, cached) -> voice (Edge TTS, free) -> timeline
           -> frames drawn in parallel -> ffmpeg -> out/<title>/<title>_<lang>_<aspect>.mp4 (+ thumbnail, metadata)
```

Look: a simple 2D stickman (round white head, thick outline, hoodie, 8 expressions, 5 poses) in front of painted backgrounds,
slow pans/zooms, phone-message popups, word-by-word captions. Almost no real animation - that is what makes it fast.

## Install (Windows / Mac / Linux)
1. Python 3.11+ and **ffmpeg** on PATH.
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add `GEMINI_API_KEY=...` (never commit `.env`).

## Use
```
python -m storyengine prompt                       # prompt to paste into ChatGPT/Claude with your idea
python -m storyengine validate stories/my.json     # check the file
python -m storyengine check-gemini                 # does your key have free image generation?
python -m storyengine run stories/my.json          # vertical, Gemini backgrounds, English/Hindi from the file
python -m storyengine run stories/my.json --lang hi --aspect 16:9
python -m storyengine run stories/my.json --quality draft   # half-res, ~5x faster, for a quick look
python -m storyengine run stories/my.json --bg library      # use your own images in assets/library/
python -m storyengine run stories/my.json --music song.mp3  # quiet looped music bed
```
Options: `--lang hi|en`, `--aspect 9:16|16:9` (default 9:16), `--bg gemini|library|placeholder`, `--voice edge|silent`,
`--quality draft|final`, `--no-captions`, `--workers N`.

Try it without any account: `python -m storyengine run stories/example_bus_en.json --bg placeholder --voice silent --quality draft`

## Status (what has actually been tested)
- Tested: story validation, character/faces/poses, backgrounds fallback and caching, Hindi (Devanagari) and English captions,
  phone/title overlays, camera moves, parallel rendering, ffmpeg mux, 9:16 and 16:9, 19 automated tests.
- Speed measured on one slow core: full 1080x1920 renders at ~2x real time (25 s of video in ~51 s), draft at ~2.5x faster.
  Shots render in parallel, so more cores help almost linearly.
- **Not yet tested against the real services** (blocked in the build sandbox): Gemini image generation, Edge TTS voices and word
  timings. Code for both is written and unit-tested with mocks. Run `check-gemini`, then a real `run`, and report what happens.
- Not built yet: sound effects, scene-specific music, more poses. See docs/ROADMAP.md.

More: [story format](docs/STORY_FORMAT.md) - [backgrounds](docs/BACKGROUND_GENERATION.md) - [asset sources](docs/ASSET_SOURCES.md)
