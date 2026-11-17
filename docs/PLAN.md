# Plan

## 1. What we want
- Stickman story videos like the reference clip (16:9 first, 9:16 as an option).
- Fast generation: cheap render settings, no raytracing, no heavy 3D characters.
- Backgrounds come from **existing image libraries**, not hand-painted or modelled.
- One command per episode: `python make.py episodes/<name>`.

## 2. Why this is fast
- The character is flat/toon (capsule body, sphere head, thin limbs, outline). Few polygons.
- Backgrounds are image planes (photos/paintings), not modelled sets.
- Motion is mostly camera moves (push-in, pan, slight parallax) and expression swaps.
- Render with **EEVEE (low samples) or Workbench**, resolution 720p, then upscale/encode with ffmpeg.
- Static shots can be rendered as 1 frame and held by ffmpeg instead of rendering every frame.

Target budget (to be measured, not promised): under ~1 s per frame at 720p, so a 2-min 30 fps video
is a few minutes to render. Frame-holding on static shots should cut that a lot further.

## 3. Pipeline
```
idea -> script -> shots.json -> validate -> voice (TTS + word timings)
     -> build scene in Blender (bg plane + stickman + camera moves)
     -> render (draft / final) -> ffmpeg edit (voice, music, sfx, captions) -> out/*.mp4
```
Reuse ideas/code from the `roblox-animation` repo: `voiceover.py`, `eleven.py`, `edit.py`
(captions, audio mix), `validate.py`/`vocab.py` pattern, `make.py` orchestration.
Replace the Roblox rig/sets/props with the stickman rig and image-plane backgrounds.

## 4. Backgrounds from libraries
- Pull from free libraries (see ASSET_SOURCES.md), store under `assets/library/` (git-ignored) with
  a `assets/catalog.json` listing: file, source, license, tags (e.g. `bus_interior`, `night`, `fog`).
- Tag-based lookup: a shot asks for `"bg": "bus_interior night"`; the engine picks a matching image.
- **Unify the look** so mixed images feel like one video: a color grade in the Blender compositor or
  ffmpeg (dark blue/teal tint, vignette, film grain, light fog overlay). This matters more than the source.
- Keep a `CREDITS.md` generated from the catalog for any license that requires attribution.
- Optional later: Poly Haven HDRIs as 3D backgrounds for real camera parallax.

## 5. Stickman character
- Built in code (Blender Python), same every episode. Layers: body, hoodie color, head, face.
- Faces: a small atlas of ~8 expressions (neutral, worried, scared, sweating, shocked, smile, sad, angry).
- Poses: sit, stand, walk, hold phone, point, turn head. Simple keyframes, no IK needed to start.
- Outline: inverted-hull outline or Freestyle off; test which is cheaper.

## 6. shots.json (draft schema)
See `episodes/example/shots.json`. Each shot: text (narration), background query, character pose
and face, camera move, optional on-screen text (phone message), optional sfx.

## 7. Milestones
1. **M1 - Proof of speed:** one image plane + one static stickman + camera push-in. Measure render time.
2. **M2 - Character:** rig, 8 faces, 5 poses.
3. **M3 - Voice + captions:** TTS (Hindi + English), word-timed captions, audio mix.
4. **M4 - Library:** download script, catalog, tag lookup, look-unifying grade.
5. **M5 - Full episode:** script -> mp4 in one command, 16:9 and 9:16.
6. **M6 - Polish:** phone-text popups, SFX/music library, thumbnail, publish folder.

## 7b. Decided
- Language (`hi`/`en`) and aspect (`9:16` default / `16:9`) are selectable per video.
- Backgrounds: free libraries or Gemini-generated masters, see [BACKGROUND_GENERATION.md](BACKGROUND_GENERATION.md).

## 8. Open questions
- Which TTS: Edge TTS (free) vs ElevenLabs?
- Does the free Gemini tier actually allow image generation for this key (test call needed)?
- Do we accept photo backgrounds with a painterly filter, or need illustrated packs?
- Is Blender required for everything, or is Blender only the character/camera and ffmpeg does the rest?
  (Decide after M1 timing.)

## 9. Rules
- Commits are authored as Om (git user name "Om yadao"), never as Claude.
- Never commit `.env`, API keys or tokens.
- Check each asset's license before using it in a monetized video; record it in the catalog.
