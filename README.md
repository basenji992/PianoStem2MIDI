# Piano MIDI Mac

MP3 → HTDemucs 6s (piano stem) → Transkun V2 → Salamander C5

## 使い方
1. ZIP を解凍してください。古いプロジェクトとは別フォルダに置いてください。
2. `render.command` と同じフォルダに MP3（複数可）と `SALC5-Light-SF-v2_7.zip` を置いてください。ZIP は解凍不要です。
3. `render.command` をダブルクリックするか、フォルダをターミナルで開き `bash render.command` を実行してください。引数不要です。

Homebrew とネット接続が必要です。uv、FFmpeg、FluidSynth がなければ brew でインストールします。初回は uv が Python 3.11 と依存パッケージを準備し、Demucs のモデルも公式配布元から取得します。Transkun のソース ZIP や手動でのモデル指定は不要です。既存の別プロジェクトの uv 環境を変更しません。

## 出力（output/曲名/）
- Piano-separated.wav: 元音源から分離したピアノ（float WAV）
- Piano-separated.mp3: 同じ分離音源の 320 kbps MP3（公式 Transkun CLI への入力兼聴取用）
- Piano.mid: 採譜 MIDI
- Salamander-Piano.wav: Salamander C5 Light で再生した WAV
- Salamander-Piano.mp3: 同じ再生音源の 320 kbps MP3

CPU を使用します。処理中はターミナルを閉じないでください。途中で停止した場合は同じコマンドで再実行できます。元 MP3 と分離設定が変わっていなければ完成済みのピアノ分離 WAV を再利用します。強制的に再分離する場合は該当曲の output フォルダ内の `.separation-source.txt` または `Piano-separated.wav` を削除してください。再実行すると出力ファイルは上書きされます。元 MP3 は変更しません。

Demucs は学習済みのピアノ分離モデルを使います。歌声や弦楽器の残留、ピアノ音の欠落は起こり得ます。分離に失敗した場合、混合音源を代用して採譜することはありません。まず Piano-separated.mp3 を確認してください。

## バージョン
Python 3.11、torch/torchaudio 2.5.1、Demucs 4.0.1、Transkun 2.0.1。Transkun の pkg_resources 利用に合わせ setuptools を 81 未満に固定しています。

公式資料: https://github.com/facebookresearch/demucs / https://github.com/Yujia-Yan/Transkun / https://www.fluidsynth.org/wiki/UserManual/
