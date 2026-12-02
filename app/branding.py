import time
from pathlib import Path

APP_NAME = "ShadowLab"
TAGLINE = "Local AI Voiceover Studio"
VERSION = "1.0.0"
REPO_URL = "https://github.com/shahriarmunem10/shadowlab"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
ICON = ASSETS / "icon.png"
EMBLEM = ASSETS / "emblem.png"

STAR_MIN_SUCCESSES = 3
STAR_MIN_INTERVAL_DAYS = 10
STAR_MAX_SHOWS = 4


def should_show_first_launch(settings):
    return (
        not settings.get("first_run_done")
        and bool(settings.get("star_prompt_enabled"))
        and not settings.get("star_done")
    )


def record_success(settings):
    settings.set("success_count", int(settings.get("success_count")) + 1)
    settings.save()


def should_show_star_prompt(settings, now=None):
    now = now or time.time()
    if not settings.get("star_prompt_enabled") or settings.get("star_done"):
        return False
    if int(settings.get("success_count")) < STAR_MIN_SUCCESSES:
        return False
    shown = int(settings.get("star_shown_count"))
    if shown >= STAR_MAX_SHOWS:
        return False
    last = float(settings.get("star_last_shown"))
    if last and now - last < STAR_MIN_INTERVAL_DAYS * 86400:
        return False
    return True


def record_shown(settings, now=None):
    settings.set("star_shown_count", int(settings.get("star_shown_count")) + 1)
    settings.set("star_last_shown", now or time.time())
    settings.save()


def mark_done(settings):
    settings.set("star_done", True)
    settings.save()
