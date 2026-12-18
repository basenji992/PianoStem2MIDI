#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
trap 'printf "\n処理が中断されました。上のエラーを確認してください。\n" >&2' ERR
if ! command -v brew >/dev/null 2>&1; then
    echo 'Homebrew が必要です: https://brew.sh/' >&2
    exit 1
fi
if [ ! -f SALC5-Light-SF-v2_7.zip ]; then
    echo 'SALC5-Light-SF-v2_7.zip を render.command と同じフォルダに置いてください。' >&2
    exit 1
fi
shopt -s nullglob nocaseglob
songs=( *.mp3 *.wav )
if [ "${#songs[@]}" -eq 0 ]; then
    echo 'MP3 または WAV を render.command と同じフォルダに置いてください。' >&2
    exit 1
fi
missing=()
for pair in 'uv:uv' 'ffmpeg:ffmpeg' 'fluidsynth:fluid-synth'; do
    exe=${pair%%:*}
    formula=${pair#*:}
    if ! command -v "$exe" >/dev/null 2>&1; then missing+=("$formula"); fi
done
if [ "${#missing[@]}" -gt 0 ]; then brew install "${missing[@]}"; fi
# Keep this project's environment separate from any earlier Python 3.13 project.
unset VIRTUAL_ENV
export UV_PROJECT_ENVIRONMENT="$PWD/.venv"
export PYTHONUNBUFFERED=1
uv sync --python 3.11
uv run --no-sync python pipeline.py "$@"
printf '\n完了: %s/output\n' "$PWD"
if [ "$(uname -s)" = Darwin ]; then open "$PWD/output" || true; fi
