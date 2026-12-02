import shutil
import zipfile
from pathlib import Path

from pipeline.generator import safe_name

FILE_KEYS = (("wav", "Voiceover (WAV)"), ("mp3", "Voiceover (MP3)"), ("srt", "Subtitles (SRT)"), ("vtt", "Subtitles (VTT)"), ("txt", "Transcript (TXT)"))


def available_files(result):
    out = []
    for key, name in FILE_KEYS:
        p = result.get(key)
        if p and Path(p).exists():
            out.append((key, name, p))
    return out


def export_files(result, dest_dir, keys, make_zip, project_name):
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    for key in keys:
        p = result.get(key)
        if p and Path(p).exists():
            target = dest / Path(p).name
            shutil.copy2(p, target)
            copied.append(str(target))
    if make_zip:
        base = Path(result["project_dir"])
        zpath = dest / f"{safe_name(project_name)}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for f in base.rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(base.parent))
        copied.append(str(zpath))
    return dest, copied
