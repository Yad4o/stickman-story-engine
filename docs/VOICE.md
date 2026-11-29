# Voice (storytelling narration)

`--voice auto` (default): **ElevenLabs** if `ELEVENLABS_API_KEY` is in `.env`, otherwise the free Edge voice (robotic).
If ElevenLabs fails (no credits, bad key, network) in `auto` mode, the *whole* video is voiced with Edge and a loud WARNING is
logged, so one video never mixes two voices. Use `--voice elevenlabs` to make it an error instead.

## Setup
1. Put `ELEVENLABS_API_KEY=...` in `.env`.
2. `python -m storyengine check-elevenlabs` -> shows your plan and credits.
3. `python -m storyengine voices` -> lists voices on your account. Pick one and set in `.env`:
   `ELEVENLABS_VOICE_ID=<name or id>` (or `ELEVENLABS_VOICE_HI` / `ELEVENLABS_VOICE_EN`, or `"eleven_voice"` in a story file).
   For Hindi, choose a voice that says Hindi in its language/accent labels, or one from the Voice Library that you add to your account.
   Without a choice, a premade narration voice ("Brian") is used; it can speak Hindi but with an accent.

## Acting the story with audio tags (Eleven v3)
The default model is `eleven_v3`, which performs `[audio tags]` written in the text:
`[whispers] [nervous] [sighs] [gasps] [crying] [trembling voice] [breathless] [ominous] [softly]` and pauses
`[short pause]` `[long pause]`. In a story file, put the tagged line in `speech` and keep `text` (the captions) clean:

```json
{"text": "Beta, open the door. It's me. Mom.",
 "speech": "[softly][sweetly] Beta, open the door. [short pause] It's me. [short pause] Mom."}
```
`"delivery": "whisper"` (also calm, scared, sad, shocked, creepy, urgent, crying, tense, exhausted) is a shortcut that adds one tag.
`python -m storyengine prompt` already tells ChatGPT/Claude how to write these.

Tips: vary the tags, whisper at danger, a `[long pause]` before a reveal, short sentences, ellipses. Tags are always English.
Stability is "Natural" by default (`ELEVENLABS_STABILITY=0.0` is more dramatic but less predictable, `1.0` is steadier).
Other models (`ELEVENLABS_MODEL=eleven_multilingual_v2`) ignore tags, so they are stripped automatically.
Edge/silent voices also never read tags aloud.

## Credits
Roughly 1 credit per character on Eleven v3 (tags count). `validate` prints the character count of a story: the example stories are
about 2,200 characters (~2 minutes). Compare with your plan's monthly credits (`check-elevenlabs`). Clips are cached in
`.cache/voice/`, so re-rendering the same story, aspect or captions costs nothing; only changing a line costs credits for that line.

## Troubleshooting: "no sound in the video"
Every run now reads the finished mp4 back and prints `audio check: aac track present, mean volume -NN dB`.
If it raises "NO audio track" or "audio is silent", send me that message. If the check says the track is there but your player is silent:
- Ubuntu's default "Videos" player often lacks the AAC decoder. Try VLC (`sudo apt install vlc`) or mpv, or
  `sudo apt install ubuntu-restricted-extras`.
- The narration is also saved on its own next to the video: `out/<title>/<title>_<lang>_narration.mp3`.
- Inspect: `ffprobe -hide_banner out/<title>/<video>.mp4` must list both a `Video: h264` and an `Audio: aac` stream.
