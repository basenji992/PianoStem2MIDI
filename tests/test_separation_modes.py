import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pipeline


class SeparationModesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / ".work").mkdir()
        self.out = self.root / "output"
        self.sf = self.root / "piano.sf2"
        self.calls = []

    def fake_run(self, *args, **kwargs):
        self.calls.append(args)
        if "-m" in args and "demucs" in args:
            work = Path(args[args.index("-o") + 1])
            stem = work / "htdemucs_6s" / "input" / "piano.wav"
            stem.parent.mkdir(parents=True)
            stem.write_bytes(b"w" * 100)
        elif str(args[1]).endswith("transkun_inference.py"):
            Path(args[3]).write_bytes(b"MThd" + b"midi")
        else:
            Path(args[-1]).write_bytes(b"audio")

    def fake_render(self, sf, midi, output):
        output.write_bytes(b"rendered wav")

    def process(self, song, direct=False):
        with patch.multiple(pipeline, ROOT=self.root, OUT=self.out,
                            run=self.fake_run, render_piano=self.fake_render):
            pipeline.process(song, self.sf, no_separation=direct)

    def transcription_call(self):
        return next(c for c in self.calls if str(c[1]).endswith("transkun_inference.py"))

    def test_direct_mp3_skips_separation_and_input_conversion(self):
        song = self.root / "song.mp3"
        song.write_bytes(b"original")
        self.process(song, direct=True)
        self.assertEqual(self.transcription_call()[2], song)
        self.assertFalse(any("demucs" in c for c in self.calls))
        self.assertEqual(len(self.calls), 2)  # transcription + rendered MP3
        dest = self.out / "song" / "no-separation"
        self.assertEqual({p.name for p in dest.iterdir()},
                         {"Piano.mid", "Salamander-Piano.wav", "Salamander-Piano.mp3"})
        self.assertEqual(song.read_bytes(), b"original")

    def test_direct_wav_converts_only_in_temp_directory(self):
        song = self.root / "song.WAV"
        song.write_bytes(b"original")
        self.process(song, direct=True)
        self.assertFalse(any("demucs" in c for c in self.calls))
        self.assertEqual(self.calls[0][0], "ffmpeg")
        self.assertEqual(self.calls[0][self.calls[0].index("-i") + 1], song)
        converted = self.transcription_call()[2]
        self.assertEqual(converted.name, "input.mp3")
        self.assertFalse(converted.exists())
        self.assertEqual(song.read_bytes(), b"original")

    def test_modes_coexist_and_separated_cache_is_reused(self):
        song = self.root / "song.mp3"
        song.write_bytes(b"original")
        self.process(song)
        self.assertTrue(any("demucs" in c for c in self.calls))
        dest = self.out / "song"
        self.assertEqual(self.transcription_call()[2], dest / "Piano-separated.mp3")
        separated = {p.name: p.read_bytes() for p in dest.iterdir()}
        self.calls.clear()
        self.process(song, direct=True)
        for name, data in separated.items():
            self.assertEqual((dest / name).read_bytes(), data)
        direct = dest / "no-separation" / "Piano.mid"
        direct.write_bytes(b"direct result")
        self.calls.clear()
        self.process(song)
        self.assertFalse(any("demucs" in c for c in self.calls))
        self.assertEqual(direct.read_bytes(), b"direct result")

    def test_main_skips_wav_probe_only_in_direct_mode(self):
        song = self.root / "song.mp3"
        song.write_bytes(b"original")
        zip_path = self.root / "sound.zip"
        zip_path.touch()
        for argv, direct in [([], False), (["--no-separation"], True)]:
            with patch.multiple(pipeline, ROOT=self.root, OUT=self.out, SOUND_ZIP=zip_path), \
                 patch.object(pipeline.shutil, "which", return_value="available"), \
                 patch.object(pipeline, "soundfont", return_value=self.sf), \
                 patch.object(pipeline, "check_wav_output") as probe, \
                 patch.object(pipeline, "process") as process:
                pipeline.main(argv)
                self.assertEqual(probe.call_count, 0 if direct else 1)
                process.assert_called_once_with(song, self.sf, no_separation=direct)


if __name__ == "__main__":
    unittest.main()
