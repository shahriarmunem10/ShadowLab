import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from model_manager.status import clear_ready, env_dir, env_python, model_dir

TORCH_URL = "https://download.pytorch.org/whl/{idx}"


class EnvError(Exception):
    pass


def _console_python():
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        alt = exe.with_name("python.exe")
        if alt.exists():
            return str(alt)
    return str(exe)


def uv_base():
    from system.frozen import bundled_uv, is_frozen

    if is_frozen():
        exe = bundled_uv()
        if exe is None:
            raise EnvError("The bundled uv tool was not found. Please reinstall ShadowLab.")
        return [str(exe)]
    return [_console_python(), "-m", "uv"]


def uv_env(settings):
    env = os.environ.copy()
    env["UV_CACHE_DIR"] = str(settings.cache_dir / "uv")
    env["UV_PYTHON_INSTALL_DIR"] = str(settings.cache_dir / "python")
    env["UV_LINK_MODE"] = "copy"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _flags():
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def run_stream(cmd, log, env, cwd=None, cancel=None):
    log("$ " + " ".join(str(c) for c in cmd))
    proc = subprocess.Popen(
        [str(c) for c in cmd],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        cwd=cwd,
        creationflags=_flags(),
    )
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            log(line)
        if cancel and cancel.is_set():
            proc.kill()
            raise EnvError("Cancelled")
    return proc.wait()


def _capture(cmd, env):
    r = subprocess.run(
        [str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, creationflags=_flags()
    )
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def _clean_version(v):
    return v.split("+")[0]


def _torch_versions(py, env):
    code = (
        "import json, importlib.metadata as m\n"
        "out = {}\n"
        "for n in ('torch', 'torchaudio', 'torchvision'):\n"
        "    try:\n"
        "        out[n] = m.version(n)\n"
        "    except Exception:\n"
        "        pass\n"
        "print(json.dumps(out))\n"
    )
    rc, out, err = _capture([py, "-c", code], env)
    if rc != 0:
        return {}
    try:
        return json.loads(out.splitlines()[-1])
    except Exception:
        return {}


def _cuda_state(py, env):
    code = "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
    rc, out, err = _capture([py, "-c", code], env)
    return out.splitlines()[-1] if rc == 0 and out else f"torch import failed: {err[-300:]}"


def install_env(settings, model, log, cancel=None):
    env = uv_env(settings)
    target = env_dir(settings, model)
    py = env_python(settings, model)
    mdir = model_dir(settings, model)
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    if target.exists() and not py.exists():
        shutil.rmtree(target, ignore_errors=True)
    if not py.exists():
        log(f"[env] Creating Python {model.python} environment for {model.name}")
        rc = run_stream(uv_base() + ["venv", "--python", model.python, str(target)], log, env, cancel=cancel)
        if rc != 0:
            raise EnvError(f"Could not create a Python {model.python} environment (exit {rc})")
    base = uv_base() + ["pip", "install", "--python", str(py)]
    cpu_only = settings.get("device") == "cpu"
    packages = [p for p in model.packages if not (cpu_only and p.startswith("nvidia-"))]
    if cpu_only:
        log("[env] CPU mode is on: GPU libraries will not be installed")
    if packages:
        log("[env] Installing packages: " + ", ".join(packages))
        rc = run_stream(base + packages, log, env, cancel=cancel)
        if rc != 0:
            raise EnvError(f"Package installation failed (exit {rc})")
    if model.requirements_file:
        req = mdir / model.requirements_file
        if req.exists():
            log(f"[env] Installing {model.requirements_file}")
            rc = run_stream(base + ["-r", str(req)], log, env, cwd=str(mdir), cancel=cancel)
            if rc != 0:
                raise EnvError(f"Requirements installation failed (exit {rc})")
        else:
            log(f"[env] {model.requirements_file} not found in the model folder, skipping")
    for pkg in model.no_deps_packages:
        log(f"[env] Installing without dependencies: {pkg}")
        rc = run_stream(base + ["--reinstall", "--no-deps", pkg], log, env, cancel=cancel)
        if rc != 0:
            raise EnvError(f"Installing {pkg} failed (exit {rc})")
    if model.torch and not cpu_only:
        _swap_torch_to_cuda(settings, py, env, log, cancel)


def _swap_torch_to_cuda(settings, py, env, log, cancel):
    versions = _torch_versions(py, env)
    if "torch" not in versions:
        log("[env] PyTorch is not installed in this environment, skipping CUDA step")
        return
    state = _cuda_state(py, env)
    log(f"[env] PyTorch state: {state}")
    if state.endswith("True"):
        return
    specs = []
    reinstall = []
    for name, ver in versions.items():
        specs.append(f"{name}=={_clean_version(ver)}")
        reinstall += ["--reinstall-package", name]
    for idx in settings.get("torch_indexes"):
        log(f"[env] Trying CUDA build of PyTorch from the {idx} index")
        cmd = uv_base() + ["pip", "install", "--python", str(py), "--no-deps"] + reinstall + ["--index-url", TORCH_URL.format(idx=idx)] + specs
        rc = run_stream(cmd, log, env, cancel=cancel)
        if rc == 0:
            state = _cuda_state(py, env)
            log(f"[env] PyTorch state: {state}")
            if state.endswith("True"):
                return
            log("[env] The CUDA build of PyTorch is installed but no usable NVIDIA GPU was found (the GPU may be switched off). This model will run on the CPU.")
            return
    log("[env] WARNING: could not get a working CUDA build of PyTorch. This model will run on the CPU, which is much slower.")


def sharing_models(settings, catalog, model):
    from model_manager.status import files_complete

    return [
        m for m in catalog.values()
        if m.id != model.id and m.env_key == model.env_key and files_complete(model_dir(settings, m))
    ]


def delete_env(settings, model, catalog=None):
    clear_ready(model_dir(settings, model))
    if catalog is not None and sharing_models(settings, catalog, model):
        return False
    target = env_dir(settings, model)
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    return True


def delete_model_files(settings, model):
    d = model_dir(settings, model)
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
