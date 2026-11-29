# Story file format

One JSON file = one video. ChatGPT/Claude write it for you: run `python -m storyengine prompt`, paste the output
into the chat together with your story idea, save the reply as `stories/<name>.json`.

Check it before rendering: `python -m storyengine validate stories/<name>.json` (lists every problem at once).

| Field | Where | Notes |
|---|---|---|
| `title` | top | also becomes the folder name in `out/` |
| `language` | top | `hi` or `en`; override on the command line with `--lang` |
| `aspect` | top | `9:16` (default, Shorts) or `16:9`; override with `--aspect` |
| `style` | top | one art-style line added to every background prompt (keeps all scenes consistent) |
| `character.hoodie` | top | hex colour of the stickman's hoodie |
| `voice`, `rate` | top | optional Edge TTS voice name and speed, e.g. `en-IN-PrabhatNeural`, `+10%` |
| `eleven_voice` | top | optional ElevenLabs voice name or id (else `.env`) |
| `locations` | top | `{id: description}`; one background image is made per location |
| `shots[].text` | shot | narration, shown as captions |
| `shots[].speech` | shot | the line as acted by the voice, with `[audio tags]` for ElevenLabs v3 (see [VOICE.md](VOICE.md)); defaults to `text` |
| `shots[].delivery` | shot | optional shortcut tag: `calm whisper scared sad shocked creepy urgent crying tense exhausted` |
| `shots[].location` | shot | an id from `locations` |
| `pose` | shot | `none stand sit hold_phone point walk` |
| `face` | shot | `neutral worried scared sweating shocked smile sad angry` |
| `framing` | shot | `wide medium close` |
| `place` | shot | `left center right` |
| `camera` | shot | `auto static push_in pull_out pan_left pan_right` (`auto` rotates through moves) |
| `overlay` | shot | `{"type": "phone" or "title", "text": "...", "label": "Mom"}`; `label` is the sender line on a phone card (default "Unknown number") |
| `pause` | shot | seconds of silence after the line (default 0.35) |

Hindi: Devanagari text works out of the box (captions use Noto Sans Devanagari, included).
Hinglish in Latin letters: use `"language": "en"` with an Indian English voice such as `en-IN-PrabhatNeural` or
`en-IN-NeerjaNeural` (set as `voice`), because the Hindi voices expect Devanagari.
