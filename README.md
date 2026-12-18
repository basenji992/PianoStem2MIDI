# Piano MIDI Mac

Extract the piano from an MP3 or WAV file, transcribe it into MIDI, and render it using a sampled Yamaha C5 grand piano — all with a single command on macOS.

## Quick start

**Requirements:** macOS, [Homebrew](https://brew.sh/), and an internet connection for the initial setup.

### 1. Clone the repository

```bash
git clone https://github.com/basenji992/Piano-MIDI-Mac.git
cd Piano-MIDI-Mac
```

### 2. Download the piano SoundFont and add your audio files

Download [Salamander C5 Light v2.7](https://sites.google.com/view/hed-sounds/salamander-c5-light) (the lightweight SF2 version, 15.2 MB ZIP).

Place `SALC5-Light-SF-v2_7.zip` and your MP3 or WAV files in the repository's root directory, next to `render.command`. **Do not extract the ZIP.**

```text
Piano-MIDI-Mac/
├── render.command
├── pipeline.py
├── pyproject.toml
├── SALC5-Light-SF-v2_7.zip
├── your-song.mp3
└── another-song.wav
```

You can add multiple MP3 or WAV files to process them in one run. Use distinct filenames before the extension to avoid output directory collisions.

### 3. Run the pipeline

From the repository directory, run:

```bash
(command -v uv >/dev/null 2>&1 || brew install uv) && uv add --python 3.11 soundfile && bash render.command
```

That's it! The script installs the remaining dependencies, downloads the pretrained separation model, and processes all MP3 and WAV files in the root directory. No file paths or model arguments are required.

The first command also adds the SoundFile dependency required for saving WAV files with TorchAudio. After the initial setup, simply run `bash render.command` for subsequent songs.

## Output

Results are saved in `output/<song-name>/`:

| File | Description |
| --- | --- |
| `Piano-separated.wav` | Isolated piano audio from the original recording |
| `Piano-separated.mp3` | Isolated piano audio (320 kbps) |
| `Piano.mid` | Transcribed MIDI |
| `Salamander-Piano.wav` | MIDI rendered using Salamander C5 Light |
| `Salamander-Piano.mp3` | Rendered piano audio (320 kbps) |

The output folder opens automatically in Finder when processing finishes.

## How it works

1. [Demucs](https://github.com/facebookresearch/demucs) (HTDemucs 6s) isolates the piano stem.
2. [Transkun](https://github.com/Yujia-Yan/Transkun) (V2) transcribes the isolated piano into MIDI.
3. [FluidSynth](https://www.fluidsynth.org/) renders the MIDI using Salamander C5 Light.

The pipeline runs locally on the CPU. Python 3.11 and the Python dependencies are managed by uv. No separate Transkun source download is needed.

## Notes

- Piano separation and transcription are not always perfect, especially when the recording contains vocals or other instruments.
- Listen to `Piano-separated.mp3` to check the separation quality.
- Rerunning the script reuses the separated WAV if the input and separation settings are unchanged. To force separation again, delete that song's `Piano-separated.wav` or `.separation-source.txt` from its output directory.
- Reruns overwrite generated files but never modify the original audio files.
- The SoundFont is distributed separately; see its download page for usage terms.
