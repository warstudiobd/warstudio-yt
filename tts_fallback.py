import asyncio
from pathlib import Path
import edge_tts

VOICES_ORDER = [
    "bn-BD-NabanitaNeural",
    "bn-BD-PradeepNeural",
    "bn-IN-TanishaaNeural",
    "bn-IN-BashkarNeural",
]


async def synth_with_retry(text: str, out_mp3: Path, preferred_voice: str = "bn-BD-NabanitaNeural") -> str:
    voices = [preferred_voice] + [v for v in VOICES_ORDER if v != preferred_voice]
    last_err = None

    for voice in voices:
        for attempt in range(1, 3):
            try:
                if out_mp3.exists() and out_mp3.stat().st_size == 0:
                    out_mp3.unlink()
                communicate = edge_tts.Communicate(text=text, voice=voice)
                await communicate.save(str(out_mp3))
                if out_mp3.exists() and out_mp3.stat().st_size > 1024:
                    return f"edge-tts:{voice}"
            except Exception as e:
                last_err = e
                await asyncio.sleep(2 * attempt)

    # Optional free fallback: gTTS (if installed)
    try:
        from gtts import gTTS
        tts = gTTS(text=text, lang="bn")
        tts.save(str(out_mp3))
        if out_mp3.exists() and out_mp3.stat().st_size > 1024:
            return "gtts:bn"
    except Exception as e:
        last_err = e

    raise RuntimeError(f"TTS failed after retries: {last_err}")
