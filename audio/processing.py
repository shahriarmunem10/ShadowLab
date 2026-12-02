import os
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from system.sysinfo import ffmpeg_path


class AudioError(Exception):
    pass


def _flags():
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def run_ffmpeg(args):
    exe = ffmpeg_path()
    if not exe:
        raise AudioError("FFmpeg was not found. Run setup.bat again to install it.")
    r = subprocess.run([exe, "-y", "-hide_banner", "-loglevel", "error"] + [str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=_flags())
    if r.returncode != 0:
        raise AudioError("FFmpeg failed: " + r.stderr.strip()[-500:])


def convert_to_wav(src, dst, sample_rate=None, mono=True):
    args = ["-i", src]
    if mono:
        args += ["-ac", "1"]
    if sample_rate:
        args += ["-ar", sample_rate]
    args += ["-c:a", "pcm_s16le", dst]
    run_ffmpeg(args)


def convert_for_asr(src, dst):
    convert_to_wav(src, dst, sample_rate=16000, mono=True)


def change_speed(src, dst, speed):
    if abs(speed - 1.0) < 0.01:
        if os.fspath(src) != os.fspath(dst):
            Path(dst).write_bytes(Path(src).read_bytes())
        return
    filters = []
    s = speed
    while s > 2.0:
        filters.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        filters.append("atempo=0.5")
        s /= 0.5
    filters.append(f"atempo={s:.4f}")
    run_ffmpeg(["-i", src, "-filter:a", ",".join(filters), "-c:a", "pcm_s16le", dst])


def export_mp3(src, dst, bitrate="192k"):
    run_ffmpeg(["-i", src, "-codec:a", "libmp3lame", "-b:a", bitrate, dst])


def resample_wav(src, dst, sample_rate):
    run_ffmpeg(["-i", src, "-ar", sample_rate, "-c:a", "pcm_s16le", dst])


def read_mono(path):
    data, sr = sf.read(path, dtype="float32", always_2d=False)
    if data.ndim > 1:
        data = data.mean(axis=1)
    return data, sr


def trim_silence(audio, sr, threshold_db=-50.0, keep_ms=80):
    if audio.size == 0:
        return audio
    thr = 10 ** (threshold_db / 20.0)
    idx = np.where(np.abs(audio) > thr)[0]
    if idx.size == 0:
        return audio
    keep = int(sr * keep_ms / 1000)
    start = max(int(idx[0]) - keep, 0)
    end = min(int(idx[-1]) + keep, audio.size)
    return audio[start:end]


def silence(sr, ms):
    return np.zeros(int(sr * ms / 1000.0), dtype="float32")


def concat_audio(parts, sr, gap_ms):
    out = []
    for i, p in enumerate(parts):
        if i > 0 and gap_ms > 0:
            out.append(silence(sr, gap_ms))
        out.append(p)
    return np.concatenate(out) if out else np.zeros(0, dtype="float32")


def duration_of(path):
    info = sf.info(path)
    return info.frames / float(info.samplerate)


def write_wav(path, audio, sr):
    sf.write(path, audio, sr, subtype="PCM_16")
