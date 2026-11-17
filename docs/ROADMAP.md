# Roadmap

Decision: the engine is plain Python + Pillow + ffmpeg (no Blender). The target look is 2D, and this renders about 2x real time
on one core, is testable anywhere, and needs no Blender install. Blender can come back later if we want true 3D.

Next, in order:
1. Run `check-gemini` and a real Gemini + Edge TTS episode on the user's PC; fix whatever differs from the mocks.
2. Sound effects (phone buzz, door, footsteps, riser) triggered by shot fields; music ducking under the voice.
3. More poses (run, crouch, hands on head, lying) and a few extra faces.
4. Scene-consistent extra angles of one location (image edit with the master image as reference).
5. Batch mode: a folder of story files rendered one after another (for 2 videos/day).
6. Optional: upload helper for Shorts (title, description, hashtags from the story file).
