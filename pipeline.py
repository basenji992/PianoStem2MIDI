"""Optionally separate piano, transcribe with Transkun, and render using C5."""
from pathlib import Path
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
SOUND_ZIP = ROOT / "SALC5-Light-SF-v2_7.zip"
OUT = ROOT / "output"


DRUM_PRESET_WARNING = "fluidsynth: warning: No preset found on channel 9 [bank=128 prog=0]"


def run(*args, ignore_stderr_line=None):
    args = [str(a) for a in args]
    print("\n> " + subprocess.list2cmdline(args), flush=True)
    if ignore_stderr_line is None:
        subprocess.run(args, check=True)
        return
    # Filter only the known harmless startup diagnostic on successful renders.
    # Keep stdout live and preserve every other warning and all failure output.
    result = subprocess.run(args, stderr=subprocess.PIPE, text=True, errors="replace")
    for line in result.stderr.splitlines(keepends=True):
        if result.returncode or line.rstrip("\r\n") != ignore_stderr_line:
            sys.stderr.write(line)
    sys.stderr.flush()
    result.check_returncode()


def render_piano(sf, midi, output):
    from mido import MidiFile

    # Channel 9 (zero-based) is reserved for percussion in General MIDI.
    # Only ignore the missing drum preset if the MIDI never uses that channel.
    uses_drums = any(getattr(message, "channel", None) == 9
                     for track in MidiFile(midi).tracks for message in track)
    run("fluidsynth", "-ni", "-g", "0.5", "-r", "44100", "-T", "wav",
        "-F", output, sf, midi,
        ignore_stderr_line=None if uses_drums else DRUM_PRESET_WARNING)


def require_file(path):
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"出力ファイルがありません: {path}")


def soundfont():
    # Read only the actual SF2 member; no extraction of unrelated ZIP entries.
    with zipfile.ZipFile(SOUND_ZIP) as z:
        candidates = [i for i in z.infolist() if not i.is_dir()
                      and Path(i.filename).name.casefold() == "salc5light2.sf2"]
        if len(candidates) != 1:
            raise RuntimeError("ZIP 内の SalC5Light2.sf2 を一意に特定できません。")
        directory = ROOT / ".work"
        directory.mkdir(exist_ok=True)
        sf = directory / "SalC5Light2.sf2"
        with z.open(candidates[0]) as src, sf.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        with sf.open("rb") as f:
            header = f.read(12)
        if header[:4] != b"RIFF" or header[8:12] != b"sfbk":
            raise RuntimeError("SoundFont ファイルが不正です。")
        return sf


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def mp3(src, dst, bitrate="320k"):
    run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src,
        "-map", "0:a:0", "-c:a", "libmp3lame", "-b:a", bitrate, dst)
    require_file(dst)


def process(song, sf, *, no_separation=False):
    # Preserve all characters in filenames; no shell expansion of arguments.
    dest = OUT / song.stem
    if no_separation:
        # Keep direct and separated results side by side without overwriting either.
        dest = dest / "no-separation"
    dest.mkdir(parents=True, exist_ok=True)
    stem = dest / "Piano-separated.wav"
    stem_mp3 = dest / "Piano-separated.mp3"
    midi = dest / "Piano.mid"
    wav = dest / "Salamander-Piano.wav"
    rendered_mp3 = dest / "Salamander-Piano.mp3"
    print(f"\n===== {song.name} =====", flush=True)
    with tempfile.TemporaryDirectory(prefix="job-", dir=ROOT / ".work") as tmp:
        work = Path(tmp)
        if no_separation:
            # Transkun's CLI reads MP3. Pass existing MP3s through unchanged;
            # convert WAV inputs only in the temporary work directory.
            transcription_input = song
            if song.suffix.lower() == ".wav":
                transcription_input = work / "input.mp3"
                mp3(song, transcription_input)
            print("[1/2] Transkun V2: 原音を直接採譜（音源分離なし）", flush=True)
        else:
            fingerprint = digest(song) + "\nhtdemucs_6s|demucs-4.0.1|float32|cpu|overlap-0.25|shifts-1\n"
            marker = dest / ".separation-source.txt"
            # Reuse a completed stem if the input and separation settings match.
            if (stem.is_file() and stem.stat().st_size > 44 and marker.is_file()
                    and marker.read_text() == fingerprint):
                print("[1/3] 完成済みピアノ分離音源を再利用します。", flush=True)
            else:
                print("[1/3] HTDemucs 6s: ピアノを分離", flush=True)
                input_wav = work / "input.wav"
                run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", song,
                    "-map", "0:a:0", "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", input_wav)
                run(sys.executable, "-m", "demucs", "-n", "htdemucs_6s", "--two-stems=piano",
                    "--float32", "--overlap", "0.25", "--shifts", "1", "-d", "cpu",
                    "-o", work / "stems", input_wav)
                result = work / "stems" / "htdemucs_6s" / "input" / "piano.wav"
                require_file(result)
                os.replace(result, stem)
                marker.write_text(fingerprint)
                # Never reuse MIDI or rendered audio from a different input.
                for stale in (stem_mp3, midi, wav, rendered_mp3):
                    stale.unlink(missing_ok=True)
            # Official Transkun 2.0.1 CLI specifically uses pydub.from_mp3.
            # Keep the lossless separated WAV and provide a 320 kbps MP3 for CLI input.
            mp3(stem, work / "Piano-separated.mp3")
            os.replace(work / "Piano-separated.mp3", stem_mp3)
            transcription_input = stem_mp3
            print("[2/3] Transkun V2: ピアノ分離音源だけを採譜", flush=True)
        run(sys.executable, ROOT / "transkun_inference.py", transcription_input, work / "Piano.mid", "--device", "cpu")
        require_file(work / "Piano.mid")
        with (work / "Piano.mid").open("rb") as f:
            if f.read(4) != b"MThd":
                raise RuntimeError("MIDI ヘッダーが不正です。")
        os.replace(work / "Piano.mid", midi)
        step = "[2/2]" if no_separation else "[3/3]"
        print(f"{step} FluidSynth + Salamander C5: 高品質ピアノ再生", flush=True)
        render_piano(sf, midi, work / "Salamander-Piano.wav")
        require_file(work / "Salamander-Piano.wav")
        mp3(work / "Salamander-Piano.wav", work / "Salamander-Piano.mp3")
        os.replace(work / "Salamander-Piano.wav", wav)
        os.replace(work / "Salamander-Piano.mp3", rendered_mp3)
    print(f"完了: {dest}", flush=True)


def check_wav_output():
    """Fail before inference if Demucs cannot save a float WAV."""
    try:
        import torch
        from demucs.audio import save_audio

        with tempfile.TemporaryDirectory(prefix="piano-wav-check-") as tmp:
            probe = Path(tmp) / "probe.wav"
            save_audio(torch.zeros((2, 256)), str(probe), samplerate=44100,
                       as_float=True)
            require_file(probe)
    except Exception as exc:
        raise SystemExit(
            "Demucs cannot save WAV audio. Run 'uv sync --python 3.11' "
            "and check the SoundFile/libsndfile installation. "
            f"Original error: {exc}"
        ) from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description="Transcribe and render piano recordings.")
    parser.add_argument("--no-separation", action="store_true",
                        help="Skip Demucs and transcribe the original audio directly.")
    args = parser.parse_args(argv)
    songs = sorted(p for p in ROOT.iterdir() if p.is_file() and p.suffix.lower() in {".mp3", ".wav"}
                   and not p.name.startswith("."))
    if not songs:
        raise SystemExit("MP3 または WAV を同じフォルダに置いてください。")
    if len({p.stem.casefold() for p in songs}) != len(songs):
        raise SystemExit("拡張子を除いたファイル名が重複しています。名前を変更してください。")
    if not SOUND_ZIP.is_file():
        raise SystemExit(f"Place {SOUND_ZIP.name} in the project directory (do not extract it).")
    missing = [name for name in ("ffmpeg", "ffprobe", "fluidsynth") if shutil.which(name) is None]
    if missing:
        raise SystemExit("Missing executables on PATH: " + ", ".join(missing)
                         + ". See the installation instructions in README.md.")
    sf = soundfont()
    if not args.no_separation:
        check_wav_output()
    for song in songs:
        process(song, sf, no_separation=args.no_separation)


if __name__ == "__main__":
    main()
