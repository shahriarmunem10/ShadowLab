<p align="center">
  <img src="assets/ShadowLab_Colored_Logo.png" alt="ShadowLab" width="280">
</p>

# ShadowLab

**Local AI Voiceover Studio.** Developed by Shahriar Munem.

A lightweight Windows 11 desktop app that turns a pasted script into a voiceover and subtitles, entirely on your own computer. No paid API, no cloud inference, no subscription. Your scripts, reference voices and audio never leave your machine. Internet is only used to download the app packages and the model files.

Philosophy: **Download once. Generate locally. Export everything from one simple workspace.**

---

If ShadowLab saves you time, a star on the GitHub repository helps other people find it: https://github.com/shahriarmunem10/shadowlab

## Quick start (বাংলা)

1. ফোল্ডারটি যেকোনো জায়গায় Extract করুন (যেমন `D:\ShadowLab_App`)।
2. `setup.bat` এ ডাবল-ক্লিক করুন। এটা একবারই করতে হবে। ইন্টারনেট লাগবে, কিছু সময় নেবে।
3. `run.bat` এ ডাবল-ক্লিক করে অ্যাপ খুলুন।
4. **Model Library** থেকে যে মডেল লাগবে তার **Download** চাপুন। ডাউনলোড, এনভায়রনমেন্ট ইনস্টল ও যাচাই একসাথে নিজে নিজে হবে। শেষে স্ট্যাটাস **Ready** হবে।
5. **Voice Library** এ রেফারেন্স ভয়েস (WAV/MP3) ইমপোর্ট করুন।
6. **Studio** তে স্ক্রিপ্ট পেস্ট করুন, ভাষা ও মডেল বেছে **Generate Voiceover + SRT** চাপুন।
7. GPU বন্ধ থাকলে (বা না থাকলে): **Settings → Device → CPU only** বেছে Save করুন, **তারপর** মডেল ডাউনলোড করুন। এতে বড় CUDA ফাইল নামবে না।
8. কিছু ভেঙে গেলে `open_logs.bat` চালান, `app.log` ফাইলের শেষ অংশ কপি করে আমাকে পাঠান।

---

## Features

- **Studio.** Paste a script, choose a voice, press **Generate**. A circular progress ring shows the exact percentage, then a waveform player and a clickable subtitle list appear. **Export** always asks where to save: the default export folder, a folder you choose, or the last one you used.
- **Voice picker and cloning.** Built-in voices, your saved voices, and **Add voice** (or drop a recording onto the Studio) to clone your own. **Test** plays a short sample with an animated button.
- **Quick Transcribe** window (sidebar or Studio button): drop any audio or video, pick a Whisper model, task (transcribe or translate to English), language, optional word timings and "Extract speech", export TXT, SRT and VTT.
- **Script-aware subtitles.** Subtitle text comes from your script (so recognition mistakes never appear) and timing comes from the recognized words. Other modes: recognized text, and script timing without any recognition.
- **Voices:** the full Qwen3-TTS family (1.7B and 0.6B Base for cloning, 1.7B and 0.6B CustomVoice with nine premium voices and style instructions, 1.7B VoiceDesign to create a voice from a text description), Chatterbox V3, Chatterbox-Turbo, Kokoro (English, built-in voices), BanglaBox and EMTIAZZ VITS (Bangla).
- **Create a voice from a prompt.** Pick Qwen3-TTS VoiceDesign, describe the voice, press **Test**, and use **Save this voice to my library** to keep it. Then clone that voice with a Base model for a consistent long voiceover (this is the workflow the Qwen team recommends).
- **Whisper family:** Tiny and Base (English), Small, Large-v3-Turbo, Large-v3, and the Bangla Whisper model.
- **Natural reading of text:** numbers, years, currencies, percentages, ordinals, units and common abbreviations are written out for the voice (English and basic Bangla numbers). Subtitles keep your original text. Use **Spoken text** to preview and **Pronunciation** for your own word list.
- **Compare voices (A/B)** and **Presets** (CPU Fast, Balanced, Best quality).
- **Themes:** Shadow Violet (default), Aurora, Graphite (minimal) and Pearl (light), switchable instantly. A collapsible sidebar keeps the workspace roomy.
- **Notifications:** a desktop notification (and optional sound) when a voiceover or a model is ready.
- **First launch:** a friendly, optional invitation to star the project on GitHub. It can be closed, postponed or switched off.

## Windows app (EXE and installer)

Download the latest build from the **Releases** page of this repository:

- `ShadowLab-Setup-<version>.exe` installs ShadowLab like normal Windows software (Start menu entry, optional desktop shortcut, uninstaller). No administrator rights are needed.
- `ShadowLab-<version>-portable-win64.zip` is the same app without installing: extract it and run `ShadowLab.exe`.

You do not need Python or `setup.bat` for the EXE. Models are still downloaded from the Model Library the first time you need them, and each model installs its own Python environment on first use (this needs an internet connection once). Your data stays in `D:\ShadowLab` (or the folder you choose in Settings), so updating or reinstalling the app never deletes your models, voices or outputs.

Windows SmartScreen may say "Windows protected your PC" because the app is not signed with a paid code-signing certificate. Press **More info**, then **Run anyway**.

### How the build works

Every time a tag such as `v1.0.0` is pushed, the workflow in `.github/workflows/build-windows.yml` runs on a Windows server: it packages the app with PyInstaller (`ShadowLab.spec`), starts the packaged app in a self-test mode (`ShadowLab.exe --selftest`), builds the installer with Inno Setup (`installer/ShadowLab.iss`), and attaches both files to a GitHub Release. You can also run it by hand from the **Actions** tab (**Run workflow**) to get the files as a downloadable artifact without making a release.

To make a release: change `VERSION` in `app/branding.py`, commit, then

```
git tag v1.0.0
git push origin v1.0.0
```

The tag must match `VERSION`, otherwise the build stops with a clear message.

To build on your own PC instead, run `setup.bat` once and then `build_exe.bat`. The result is in `dist\ShadowLab\ShadowLab.exe`.

## CPU-only mode (GPU switched off)

ShadowLab runs without a GPU. In **Settings > Device** choose **CPU only** and save, then download the models. In this mode the installer skips every GPU library (CUDA PyTorch, cuBLAS, cuDNN), so downloads are smaller, and every model runs on the processor.

CPU mode is much slower than a GPU. Some practical advice: try a one-minute script first. The Bangla VITS model and Chatterbox are the most practical on a CPU, while Qwen3-TTS 1.7B is very slow there. For subtitles, choose **Script chunk timing** to skip speech recognition entirely, or accept that Whisper Large-v3 takes a long time on a CPU for a 20-25 minute voiceover.

To use the GPU again later, set Device back to **Auto**, then press **Repair / Retry** on each model so that the CUDA build of PyTorch is installed.

## Tech stack

| Layer | Technology |
|---|---|
| Desktop GUI | Python 3.12 + PySide6 (Qt), Qt stylesheets |
| Model environments | One isolated Python virtual environment per model, created with `uv` (it downloads the right Python version itself) |
| Model workers | One subprocess per model, talking JSON lines over stdin/stdout. The process exits after use, so GPU memory is always released |
| TTS | Qwen3-TTS (`qwen-tts`), Chatterbox Multilingual V3 and Chatterbox-Turbo (`chatterbox-tts`), Kokoro (`kokoro`), BanglaBox (its own inference code), EMTIAZZ VITS (`coqui-tts`) |
| ASR | `faster-whisper` (Tiny, Base, Small, Large-v3-Turbo, Large-v3), `transformers` pipeline (Bangla) |
| Downloads | Own resumable downloader against the Hugging Face file API (pause/resume, retry, SHA-256 verification, disk-space check) |
| Audio | FFmpeg (bundled through `imageio-ffmpeg`), `soundfile`, `numpy` |
| Background work | `QThread` |
| Configuration | JSON |

## Folder structure

```
ShadowLab/
  setup.bat            one-time setup for running from source (creates .venv, installs app packages)
  build_exe.bat        builds dist\ShadowLab\ShadowLab.exe on your own PC
  ShadowLab.spec       PyInstaller recipe for the Windows app
  shadowlab.py         launcher used by the packaged app
  installer/           Inno Setup script for ShadowLab-Setup.exe
  .github/workflows/   automatic Windows build and release
  run.bat              start the app without a console window
  run_debug.bat        start the app with a console (for troubleshooting)
  open_logs.bat        open the log folder
  requirements-app.txt packages for the app itself
  app/                 main window, pages (Home, Studio, Model Library, Voice Library, Settings), widgets, themes, icons
  assets/              logos, app icon and the Inter font
  engines/             worker client + engines/workers/*.py (one worker script per model)
  model_manager/       catalog.json (all models), downloader, status detection, environment installer
  audio/               text chunking and audio processing (trim, speed, merge, MP3 export)
  subtitles/           SRT and VTT building, segmentation, script alignment
  textnorm/            number, date and abbreviation reading, pronunciation dictionary
  voice_library/       reference voice storage
  pipeline/            the Generate workflow (TTS stage, merge, ASR stage, subtitles)
  system/              settings, logging, GPU/RAM/disk info
  config/              settings.json (created on first run)
  tests/               automated tests (use fake models, no GPU needed)
```

Your data lives outside the app folder, by default in `D:\ShadowLab\` (falls back to a `data` folder next to the app if there is no D: drive; an existing `D:\LocalVoiceStudio` folder from an early test build is kept and can be renamed in Settings):

```
D:\ShadowLab\
  Models\<model-id>\   downloaded model files
  Envs\<model-id>\     that model's private Python environment
  Voices\<voice-id>\   reference voices (reference.wav + voice.json)
  Exports\<project>\   files you export with the default folder option
  Outputs\<project>\   voiceover.wav, voiceover.mp3, subtitles.srt, transcript.txt, paragraph_audio\, project_settings.json, script.txt
  Cache\               uv package cache and the Python versions uv downloads
  Logs\app.log
```

Every folder can be changed in **Settings**.

## Setup

Requirements: Windows 11, an up-to-date NVIDIA driver (for the GPU), an internet connection for the first run, and about 40 GB of free disk space on the drive you choose for models (all six models plus their environments; an estimate, the Model Library shows the real size while downloading).

Python 3 only has to exist on the PATH so that `setup.bat` can start. The app and every model use their own Python versions, installed automatically by `uv`.

1. Extract the ZIP.
2. Double-click `setup.bat`. Wait for "Setup finished".
3. Double-click `run.bat`.

## Using the app

**Model Library.** Press **Download** on a model. The card shows progress, speed, remaining size and status. The steps happen automatically: download and checksum verification, then the model's private environment is installed (with a CUDA build of PyTorch where needed), then the model is loaded once as a real test. Only after that does the status become **Ready**. Buttons: Pause/Resume, Cancel, Open folder, and **Delete...** which can remove only the environment or the model files too. An interrupted download resumes from where it stopped, even after restarting the app.

**Voice Library.** Import WAV or MP3. The file is stored locally and converted to a 24 kHz mono reference. Choose which cloning models a voice may be used with (a voice is never assumed to work with another model). The optional transcript of the reference helps Qwen3-TTS.

**Studio.**
1. Paste or import the script. Blank lines separate paragraphs.
2. Pick the language, voice model, voice profile, speed, output format and sample rate. Only settings the chosen model supports are shown.
3. Pick the subtitle options. Timing source can be speech recognition (default) or the script's own chunk timing.
4. Press **Generate Voiceover + SRT**.

The app checks the script and model status, checks RAM and VRAM, generates audio chunk by chunk, saves each paragraph, unloads the voice model, loads the subtitle model, transcribes, writes the SRT and TXT, and unloads it again. The **Paragraphs** tab lets you play or regenerate a single paragraph (the final voiceover is re-merged automatically; press Generate again to rebuild the subtitles). Unchanged paragraphs are reused, so a cancelled or failed run can continue where it stopped. The **Output** tab has playback, the subtitle editor (table with timing and text, play from the selected row, merge, add, delete, save), export of files, and export of the whole project as a ZIP.

## How to test the main features

1. **Setup test.** After `setup.bat`, `run.bat` opens the window. Settings > **Check system** should show Python, uv, FFmpeg, RAM and disk space.
2. **Download test (start with the smallest).** Download **EMTIAZZ Bangla VITS** or **Whisper Large-v3-Turbo-BN**. While it downloads press Pause, then Resume. Close the app mid-download, reopen it, press Resume download: it must continue, not restart.
3. **Ready test.** The card must end in **Ready**. If it ends in Error, open `open_logs.bat` and send me the end of `app.log`.
4. **English voiceover.** Download Whisper Large-v3 and Qwen3-TTS (or Chatterbox). Import a clean 5-15 second English reference voice, paste a short script of 2-3 paragraphs, Generate. Check `voiceover.wav`, `subtitles.srt`, `transcript.txt` in the project folder.
5. **Bangla voiceover.** Download BanglaBox (or VITS) and Whisper Large-v3-Turbo-BN. Language: Bangladeshi Bangla. BanglaBox works without importing a voice (it uses the voice bundled with the model), or import your own.
6. **Subtitle editor.** Open it from the Output tab, edit a line, Save, and open the SRT in a video editor.
7. **Long script.** Try a 5 minute script first, then 10, then 20-25 minutes. Watch VRAM in the status bar. If it runs out, lower the text chunk size or keep CPU fallback on.
8. **Memory release.** During the subtitle stage the voice model must be gone: VRAM in the status bar should drop between the two stages.

## Notes and limitations

- **Not yet tested on real hardware:** Kokoro (it downloads a small English language helper on first verification), Chatterbox-Turbo (shares the Chatterbox environment), the Whisper family and the new interface behaviour with real audio playback. Send the log if any model ends in Error.
- Bangla number reading is basic (numbers, percentages, simple currency). Use the Pronunciation dictionary for anything unusual.

- **Tested here:** the whole workflow (chunking, paragraph reuse, regeneration, merging, WAV/MP3, speed change, SRT generation and editing, resumable downloads with pause, cancel, interrupted connections, checksum and conflicting-file handling, GUI startup) was tested with simulated model workers. The real models need a real GPU and large downloads, so **they could not be run in the build environment**. Expect a fix round for the model adapters after your first real run. The log files are written to make that quick.
- **BanglaBox** is an anonymous research artifact with its own inference code. The adapter first tries to use its Python API and automatically falls back to its command-line script (slower, because it reloads the model each chunk). The verification step writes the API it found into the log. The repository could change or disappear.
- **EMTIAZZ VITS** adapter is experimental: it looks for a `.pth` checkpoint and `config.json` and loads them with `coqui-tts`. The verification log lists the files it found.
- **Qwen3-TTS** at 1.7B parameters is tight on 6 GB of VRAM. If memory runs out, the app switches to the CPU when CPU fallback is on (much slower). FlashAttention is not used on Windows.
- **Chatterbox** has no Bangla. Both Chatterbox and BanglaBox outputs follow their own licenses and Chatterbox adds an inaudible watermark.
- **Speed** is applied after generation with FFmpeg time-stretching, since the models have no speed control. Stay between 0.8 and 1.2 for natural sound.
- **Bangla subtitle timing** comes from segment timestamps of a fine-tuned model and may need editing. "Script chunk timing" gives exact text and approximate timing without recognition.
- **Script alignment** is done by matching your script words to the recognized words (no separate aligner model). For Bangla the recognition model gives segment-level timing, so word timing is estimated inside each segment. Check Bangla subtitles in the editor.
- **EXE packaging** is not included. The delivery is the portable `setup.bat` / `run.bat` project. A PyInstaller build with PyTorch and several model environments is a separate, risky step.
- **GPU info:** the status bar reads NVIDIA driver information. If the driver blocks it, the bar shows only RAM. Generation still works, and the verification step reports whether PyTorch can use CUDA.
- Every model's license must be checked before commercial use. Known from the model pages: Chatterbox and Chatterbox-Turbo MIT, BanglaBox MIT, Kokoro Apache-2.0, the faster-whisper Whisper builds MIT, Whisper Large-v3-Turbo-BN Apache-2.0. The Inter font in `assets/fonts` is under the SIL Open Font License. The Qwen3-TTS and EMTIAZZ VITS licenses were not confirmed, so check their model cards.

## Adding a new model later

Add an entry to `model_manager/catalog.json` (repo, files, Python version, packages, worker script name, parameters) and write `engines/workers/<name>_worker.py` with `load`, `unload`, `set_voice`, `synth` and `check` handlers, following the existing workers. The Model Library, Studio and pipeline pick it up automatically.

## Running the automated tests (optional)

```
.venv\Scripts\python.exe tests\test_pipeline.py
.venv\Scripts\python.exe tests\test_downloader.py
.venv\Scripts\python.exe tests\test_text_and_srt.py
```
