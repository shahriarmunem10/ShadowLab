import os
import shutil
import sys

import psutil


def ram_info():
    vm = psutil.virtual_memory()
    return {"total": vm.total, "available": vm.available, "percent": vm.percent}


def gpu_info():
    try:
        import pynvml

        pynvml.nvmlInit()
        h = pynvml.nvmlDeviceGetHandleByIndex(0)
        name = pynvml.nvmlDeviceGetName(h)
        if isinstance(name, bytes):
            name = name.decode("utf-8", "replace")
        mem = pynvml.nvmlDeviceGetMemoryInfo(h)
        return {"name": name, "total": int(mem.total), "free": int(mem.free), "used": int(mem.used)}
    except Exception:
        return None


def disk_free(path):
    p = os.fspath(path)
    while p and not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return shutil.disk_usage(p or ".").free


def ffmpeg_path():
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def fmt_bytes(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024


def python_info():
    return f"{sys.version.split()[0]} ({sys.executable})"
