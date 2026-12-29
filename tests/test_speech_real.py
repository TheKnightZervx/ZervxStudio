import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from zervx_ai_editor.subtitle_engine.transcribe import available, transcribe


@unittest.skipUnless(os.name == "nt" and available() and os.environ.get("ZERVX_SPEECH_TEST"),
                     "needs Windows speech synthesis, faster-whisper and ZERVX_SPEECH_TEST=1")
class RealSpeechTests(unittest.TestCase):
    def test_english_speech_is_recognised(self):
        with tempfile.TemporaryDirectory() as temp:
            wav = Path(temp) / "speech.wav"
            script = ("Add-Type -AssemblyName System.Speech;"
                      "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
                      f"$s.SetOutputToWaveFile('{wav}');"
                      "$s.Speak('The quick brown fox jumps over the lazy dog.');$s.Dispose()")
            subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)
            result = transcribe(wav, language="en", model="tiny", device="cpu",
                                model_dir=temp + "/models", allow_download=True)
            text = " ".join(s.text for s in result).lower()
            self.assertIn("fox", text)
            self.assertTrue(result[0].words)


if __name__ == "__main__":
    unittest.main()
