# Backgrounds

Fully automatic: no review step, no manual regeneration.

- One image per **location** (not per shot). A 2-minute story uses 6-8 locations.
- Each image is cached in `.cache/bg/` under a hash of (provider, aspect, style, description). Same story again = zero API calls.
  Changing the description or style makes a new image; switching aspect makes a new image.
- The stickman is drawn by code, never generated, so he is identical in every shot.
- Camera moves (push-in, pans) are crops of the one image, so a location looks the same across all its shots.
- Every background gets the same dark teal colour grade and vignette, so mixed sources feel like one video.

## Providers (`--bg`)
- `gemini` (default): Google image model, key in `.env` as `GEMINI_API_KEY`. Calls are paced (~6.5 s apart) for the free tier.
  If Gemini fails the run continues: a quota/key problem disables Gemini for the rest of the run, other errors only affect that
  location. Failed locations get a placeholder and the result is listed in `out/<title>/metadata.json` under `backgrounds`.
- `library`: your own images at `assets/library/<location_id>.png|jpg|webp` (free packs, see ASSET_SOURCES.md).
- `placeholder`: generated dark scene. For tests.

## Free tier
Whether the free Gemini tier allows image generation changes over time and varies by key. Run
`python -m storyengine check-gemini` once; it makes one real call and tells you plainly. Estimated need: 2 videos/day x 6-8
locations = about 12-16 images/day if nothing fails.
Override the model with `GEMINI_IMAGE_MODEL` in `.env` if Google renames it.
