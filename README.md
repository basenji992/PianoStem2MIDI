# Piano MIDI

Extract the piano from an MP3 or WAV recording, transcribe it into MIDI, and render it using a sampled Yamaha C5 grand piano. The pipeline runs locally on the CPU and is designed for macOS, Linux, and Windows. macOS is the original target; end-to-end compatibility on Linux and Windows has not yet been verified.

## Quick start

### 1. Clone the repository

```bash
git clone https://github.com/basenji992/PianoStem2MIDI.git
cd PianoStem2MIDI
```

### 2. Add the SoundFont and audio files

Download [Salamander C5 Light v2.7](https://sites.google.com/view/hed-sounds/salamander-c5-light) (the lightweight SF2 ZIP, about 15 MB).

Place `SALC5-Light-SF-v2_7.zip` and your MP3 or WAV files in the repository root. **Do not extract the ZIP.**

```text
PianoStem2MIDI/
├── pipeline.py
├── pyproject.toml
├── render.command
├── SALC5-Light-SF-v2_7.zip
├── your-song.mp3
└── another-song.wav
```

You can process multiple files in one run. Use distinct filenames before the extension to avoid output directory collisions.

### 3. Run the pipeline

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), [FFmpeg](https://ffmpeg.org/download.html), and [FluidSynth](https://www.fluidsynth.org/wiki/Download/) if they are not already available on your `PATH`. The FFmpeg installation must also provide `ffprobe`.

- **macOS:** `brew install uv ffmpeg fluid-synth` (requires [Homebrew](https://brew.sh/)).
- **Ubuntu/Debian:** `sudo apt install ffmpeg fluidsynth`; install uv using its official installation instructions linked above.
- **Windows:** install uv using its official installation instructions, install FFmpeg and FluidSynth from their linked download pages, and add their executable directories to `PATH`. Open a new PowerShell session afterwards.

From the repository directory, run the same command on any platform:

```bash
uv run --python 3.11 python pipeline.py
```

That's it! uv prepares Python and the required Python packages automatically, and Demucs downloads its pretrained model on the first run. All MP3 and WAV files in the repository root are processed without additional arguments. An internet connection is required for the initial setup.

On macOS, `bash render.command` is also available as a convenience launcher that installs missing Homebrew dependencies and opens the output directory in Finder when processing completes.

## Output

Results are saved in `output/<song-name>/`:

| File | Description |
| --- | --- |
| `Piano-separated.wav` | Estimated piano stem from the original recording |
| `Piano-separated.mp3` | Estimated piano stem (320 kbps) |
| `Piano.mid` | Transcribed MIDI |
| `Salamander-Piano.wav` | MIDI rendered using Salamander C5 Light |
| `Salamander-Piano.mp3` | Rendered piano audio (320 kbps) |

## How it works

1. [Demucs](https://github.com/facebookresearch/demucs) (HTDemucs 6s) isolates the piano stem.
2. [Transkun](https://github.com/Yujia-Yan/Transkun) (V2) transcribes the isolated piano into MIDI.
3. [FluidSynth](https://www.fluidsynth.org/) renders the MIDI using Salamander C5 Light.

The pipeline uses Python 3.11. No separate Transkun source download is needed. SoundFile is included as a Python dependency for TorchAudio WAV output. The pipeline tests Demucs WAV export before starting inference so a missing or broken audio backend is detected early.

## Notes

- Piano separation and transcription are not always perfect, especially when the recording contains vocals or other instruments.
- Listen to `Piano-separated.mp3` to check the separation quality.
- Rerunning the script reuses the separated WAV if the input and separation settings are unchanged. To force separation again, delete that song's `Piano-separated.wav` or `.separation-source.txt` from its output directory.
- Reruns overwrite generated files but never modify the original audio files.
- The SoundFont is distributed separately; see its download page for usage terms.
- Platform support depends on the availability of compatible PyTorch 2.5.1 and other dependency builds for your OS and CPU architecture.

## Runtime diagnostics

- The Transkun inference wrapper bypasses gradient checkpointing when gradients are disabled and explicitly selects the non-reentrant API otherwise. It uses the same CLI, model, and transcription settings.
- Model loading first requests `weights_only=True`. If the installed Transkun package's bundled `pretrained/2.0.pt` contains unsupported training metadata, it retries that bundled checkpoint only with `weights_only=False`. This relies on trusting the installed package and its model file; never replace them with an untrusted checkpoint. Custom checkpoint paths do not get this fallback. This is not a security upgrade for the pinned PyTorch version.
- FluidSynth initializes a percussion channel even for piano-only MIDI. The pipeline omits the exact missing default percussion preset diagnostic only when MIDI channel 10 (zero-based channel 9) is unused and rendering succeeds. Other warnings and errors are retained.
- Run the focused regression tests with `uv run --python 3.11 python -m unittest discover -s tests`.
