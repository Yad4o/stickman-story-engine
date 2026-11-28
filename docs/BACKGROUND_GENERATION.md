# Backgrounds

Fully automatic: no review step, no manual regeneration.

- One image per **location** (not per shot). A 2-minute story uses 6-8 locations.
- Each image is cached in `.cache/bg/` under a hash of (provider, aspect, style, description). Same story again = zero API calls.
  Changing the description or style makes a new image; switching aspect makes a new image.
- The stickman is drawn by code, never generated, so he is identical in every shot.
- Camera moves (push-in, pans) are crops of the one image, so a location looks the same across all its shots.
- Every background gets the same dark teal colour grade and vignette, so mixed sources feel like one video.

## Providers (`--bg`, default `auto`)
- `auto`: Cloudflare first, then Gemini, then placeholder. A provider without credentials is skipped. A provider that reports
  bad key / no quota / rate limit is dropped for the rest of that run. The source used for each location is written to
  `out/<title>/metadata.json` under `backgrounds`.
- `cloudflare`: Workers AI, model `@cf/black-forest-labs/flux-1-schnell`. Free daily allowance.
- `gemini`: Google image model. The free API tier has **no** image quota (`limit: 0`); billing is required.
- `library`: your own images at `assets/library/<location_id>.png|jpg|webp` (free packs, see ASSET_SOURCES.md).
- `placeholder`: generated dark scene. For tests.

## Cloudflare setup (free)
1. Create a free account at https://dash.cloudflare.com/sign-up (verify your email).
2. In the dashboard open **AI -> Workers AI** and click **Use REST API**. That page shows your **Account ID** and has a button
   to create a Workers AI API token (the token needs the Workers AI permission).
3. Copy `.env.example` to `.env` and fill in:
   ```
   CLOUDFLARE_ACCOUNT_ID=...
   CLOUDFLARE_API_TOKEN=...
   ```
4. `python -m storyengine check-cloudflare` makes one real call and says OK or what is wrong.

Menu names in Cloudflare's dashboard move around; if "Workers AI" is not where described, use the dashboard search box.

### Things to know
- FLUX.1 schnell on Cloudflare has no width/height setting, so it returns a **square** image. The engine centre-crops it to the
  video aspect (vertical keeps about 56% of the width), then upsamples. Backgrounds look a little soft at full 1080x1920; the
  fog, grade and vignette hide most of it. For true vertical output set `CLOUDFLARE_IMAGE_MODEL` to an SDXL model
  (e.g. `@cf/bytedance/stable-diffusion-xl-lightning`); the engine then sends 576x1024 itself. Quality differs, try both.
- Free allowance: Cloudflare lists $0.000053 per 512x512 tile + $0.00011 per step, so a 1024x1024 image at 4 steps is about
  $0.00065. The free daily allowance is reported as 10,000 neurons (about $0.11/day), i.e. roughly 150-170 images a day by that
  arithmetic. Third-party pages claim more. You need about 16 a day (2 videos x 8 locations).
- Prompts are limited to 2048 characters and FLUX ignores "no people" style negatives fairly often. The prompt says
  "empty scene with nobody in it"; if a person still shows up, describe the location more concretely in the story file.

## Gemini (optional, paid)
Key in `.env` as `GEMINI_API_KEY`; `python -m storyengine check-gemini` tells you if the key can generate images.
Calls are paced (~6.5 s apart). Override the model with `GEMINI_IMAGE_MODEL`.
