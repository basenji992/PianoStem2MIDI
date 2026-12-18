import contextlib
import io
import pickle
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import mido
import torch

import pipeline
from transkun_inference import checkpoint_for_inference, load_for_inference


class InferenceTests(unittest.TestCase):
    def test_no_grad_bypasses_checkpoint(self):
        original = Mock()
        x = torch.tensor([1.0])
        with torch.no_grad():
            result = checkpoint_for_inference(original)(lambda t: t + 2, x)
        self.assertEqual(result.item(), 3)
        original.assert_not_called()

    def test_grad_selects_non_reentrant(self):
        original = Mock()
        function = lambda x: x
        x = torch.tensor([1.0], requires_grad=True)
        with torch.enable_grad():
            checkpoint_for_inference(original)(function, x)
        original.assert_called_once_with(function, x, use_reentrant=False)

    def test_safe_loading_first(self):
        path = Path("model.pt").resolve()
        original = Mock(return_value="loaded")
        self.assertEqual(load_for_inference(original, path)(path), "loaded")
        original.assert_called_once_with(path, weights_only=True)

    def test_only_bundled_checkpoint_can_fallback(self):
        path = Path("bundled.pt").resolve()
        original = Mock(side_effect=[pickle.UnpicklingError(), "loaded"])
        self.assertEqual(load_for_inference(original, path)(path), "loaded")
        self.assertEqual([c.kwargs["weights_only"] for c in original.call_args_list],
                         [True, False])
        original = Mock(side_effect=pickle.UnpicklingError())
        with self.assertRaises(pickle.UnpicklingError):
            load_for_inference(original, path)(Path("custom.pt"))
        original.assert_called_once()


class RenderTests(unittest.TestCase):
    def test_filter_only_for_midi_without_percussion(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.mid"
            for channel in (0, 9):
                midi = mido.MidiFile()
                track = midi.add_track()
                track.append(mido.Message("note_on", channel=channel, note=60))
                midi.save(path)
                with patch.object(pipeline, "run") as run:
                    pipeline.render_piano("piano.sf2", path, "out.wav")
                self.assertEqual(run.call_args.kwargs["ignore_stderr_line"],
                                 pipeline.DRUM_PRESET_WARNING if channel == 0 else None)

    def test_other_diagnostics_and_failures_are_preserved(self):
        warning = pipeline.DRUM_PRESET_WARNING
        for status in (0, 1):
            stream = io.StringIO()
            script = ("import sys; print(" + repr(warning) + ", file=sys.stderr); "
                      "print('other diagnostic', file=sys.stderr); "
                      "sys.exit(" + str(status) + ")")
            with contextlib.redirect_stderr(stream):
                if status:
                    with self.assertRaises(subprocess.CalledProcessError):
                        pipeline.run(sys.executable, "-c", script, ignore_stderr_line=warning)
                else:
                    pipeline.run(sys.executable, "-c", script, ignore_stderr_line=warning)
            self.assertIn("other diagnostic", stream.getvalue())
            self.assertEqual(warning in stream.getvalue(), bool(status))


if __name__ == "__main__":
    unittest.main()
