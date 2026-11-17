# Background generation with Gemini (optional source, alongside free libraries)

## Decisions
- Output options are chosen per video, not hard-coded:
  - `language`: `hi` | `en` (voice, captions and on-screen text follow it)
  - `aspect`: `9:16` (default, for Shorts) | `16:9`
  - CLI: `python make.py episodes/<name> --lang hi --aspect 9:16`; the same fields can live in `shots.json`.
- Backgrounds can come from (a) free image libraries or (b) Gemini image generation. Selectable per episode.

## Keeping every frame consistent
- **The character is never generated.** It is built in code, so it is identical in every shot.
- Only backgrounds are generated, and **one master image per location**, reused for all shots there.
  A video of ~2 min needs roughly 6-12 locations, not one image per shot.
- Different angles inside a location = crops, zooms and pans of the master (free, instant).
- If a new angle of the same place is needed: image-edit/generation with the master image as a reference
  plus a fixed "style block" prompt (same palette, lighting, art style, camera height). Not guaranteed
  identical, so review before use.
- Keep one shared style prompt per episode, e.g. "dark painterly horror illustration, teal and amber
  lighting, fog, no characters, no text". Always add "no people" so the stickman layer is the only character.
- Generate at the target aspect ratio (or wider) and keep the subject area clear for the stickman.
- Save every generated image + prompt in `episodes/<name>/assets/` so reruns do not cost quota.

## Quota / cost (needs checking against the live pricing page, it changes often)
Free-tier availability of Gemini image models has been reported inconsistently and changed several times
in 2025-2026. Check with a real test call using your own key before planning around it.
Rough need: 2 videos/day x ~6-12 masters x ~2-3 attempts each = about 25-70 images/day.
Fallback if free tier does not allow image generation: paid usage is reported at roughly $0.04 per image
(Gemini 2.5 Flash Image), so about $1-3 per day at that volume, or use free libraries for backgrounds.
Never commit the API key; it goes only in `.env`.
