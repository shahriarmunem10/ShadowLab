import re
from dataclasses import dataclass

from audio.chunker import SENTENCE_END, SOFT_BREAK


@dataclass
class Cue:
    start: float
    end: float
    text: str


def format_time(t):
    t = max(t, 0.0)
    ms = int(round(t * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse_time(text):
    m = re.match(r"^\s*(\d+):(\d{1,2}):(\d{1,2})[,.](\d{1,3})\s*$", text)
    if not m:
        raise ValueError(f"Invalid time: {text}")
    h, mi, s, ms = m.groups()
    return int(h) * 3600 + int(mi) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000.0


def format_vtt_time(t):
    return format_time(t).replace(",", ".")


def to_vtt(cues):
    blocks = ["WEBVTT\n"]
    for c in cues:
        blocks.append(f"{format_vtt_time(c.start)} --> {format_vtt_time(c.end)}\n{c.text}\n")
    return "\n".join(blocks)


def to_srt(cues):
    blocks = []
    for i, c in enumerate(cues, 1):
        blocks.append(f"{i}\n{format_time(c.start)} --> {format_time(c.end)}\n{c.text}\n")
    return "\n".join(blocks)


def parse_srt(text):
    cues = []
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip())
    for b in blocks:
        lines = [x for x in b.split("\n")]
        if len(lines) < 2:
            continue
        idx = 0
        if "-->" not in lines[0]:
            idx = 1
        if idx >= len(lines) or "-->" not in lines[idx]:
            continue
        a, b2 = lines[idx].split("-->")
        try:
            cues.append(Cue(parse_time(a), parse_time(b2), "\n".join(lines[idx + 1:]).strip()))
        except ValueError:
            continue
    return cues


def unit_limit(max_chars, max_lines):
    if max_lines <= 1:
        return max_chars
    return int(max_chars * max_lines * 0.85)


def wrap_lines(text, max_chars, max_lines):
    text = " ".join(text.split())
    if len(text) <= max_chars or max_lines <= 1:
        return text
    words = text.split()
    if len(words) < 2:
        return text
    best = None
    for split_at in range(1, len(words)):
        a = " ".join(words[:split_at])
        b = " ".join(words[split_at:])
        score = (max(len(a), len(b)), abs(len(a) - len(b)))
        if best is None or score < best[0]:
            best = (score, a, b)
    return best[1] + "\n" + best[2]


def _split_text_units(text, max_chars, max_lines):
    limit = unit_limit(max_chars, max_lines)
    if len(text) <= limit:
        return [text]
    units = []
    for sent in [s for s in SENTENCE_END.split(text) if s.strip()]:
        if len(sent) <= limit:
            units.append(sent.strip())
            continue
        cur = ""
        for piece in [p for p in SOFT_BREAK.split(sent) if p.strip()]:
            if len(piece) > limit:
                if cur:
                    units.append(cur)
                    cur = ""
                buf = ""
                for w in piece.split():
                    if buf and len(buf) + 1 + len(w) > limit:
                        units.append(buf)
                        buf = w
                    else:
                        buf = (buf + " " + w).strip()
                if buf:
                    units.append(buf)
                continue
            if cur and len(cur) + 1 + len(piece) > limit:
                units.append(cur)
                cur = piece
            else:
                cur = (cur + " " + piece).strip()
        if cur:
            units.append(cur)
    merged = []
    for u in units:
        if merged and len(u) < max_chars // 3 and len(merged[-1]) + 1 + len(u) <= limit:
            merged[-1] = merged[-1] + " " + u
        else:
            merged.append(u)
    return merged


def distribute(units, start, end):
    total = sum(max(len(u), 1) for u in units)
    span = max(end - start, 0.01)
    cues = []
    t = start
    for i, u in enumerate(units):
        d = span * max(len(u), 1) / total
        e = end if i == len(units) - 1 else t + d
        cues.append((t, e, u))
        t = e
    return cues


def segments_to_cues(segments, max_chars=42, max_lines=2, max_duration=6.0):
    cues = []
    limit = unit_limit(max_chars, max_lines)
    for seg in segments:
        text = " ".join(seg["text"].split())
        if not text:
            continue
        start, end = float(seg["start"]), float(seg["end"])
        words = seg.get("words") or []
        needs_split = len(text) > limit or (end - start) > max_duration
        if not needs_split:
            cues.append(Cue(start, end, wrap_lines(text, max_chars, max_lines)))
            continue
        if words:
            cues.extend(_cues_from_words(words, max_chars, max_lines, max_duration))
            continue
        units = _split_text_units(text, max_chars, max_lines)
        if (end - start) > max_duration and len(units) == 1:
            n = int((end - start) // max_duration) + 1
            w = text.split()
            per = max(len(w) // n, 1)
            units = [" ".join(w[i:i + per]) for i in range(0, len(w), per)]
        for s, e, u in distribute(units, start, end):
            cues.append(Cue(s, e, wrap_lines(u, max_chars, max_lines)))
    return fix_overlaps(cues)


def cues_from_words(words, max_chars=42, max_lines=2, max_duration=6.0):
    return fix_overlaps(_cues_from_words(words, max_chars, max_lines, max_duration))


def _cues_from_words(words, max_chars, max_lines, max_duration):
    limit = unit_limit(max_chars, max_lines)
    cues = []
    cur = []
    for w in words:
        token = w["word"].strip()
        if not token:
            continue
        candidate = " ".join([x["word"].strip() for x in cur] + [token])
        too_long = len(candidate) > limit
        too_slow = cur and (w["end"] - cur[0]["start"]) > max_duration
        if cur and (too_long or too_slow):
            cues.append(_flush(cur, max_chars, max_lines))
            cur = []
        cur.append(w)
        if token and token[-1] in ".!?\u0964\u2026" and len(" ".join(x["word"].strip() for x in cur)) > limit // 2:
            cues.append(_flush(cur, max_chars, max_lines))
            cur = []
    if cur:
        cues.append(_flush(cur, max_chars, max_lines))
    return cues


def _flush(cur, max_chars, max_lines):
    text = " ".join(x["word"].strip() for x in cur)
    return Cue(float(cur[0]["start"]), float(cur[-1]["end"]), wrap_lines(text, max_chars, max_lines))


def fix_overlaps(cues, min_duration=0.3):
    out = []
    for i, c in enumerate(cues):
        start = c.start
        end = c.end
        if out and start < out[-1].end:
            start = out[-1].end
        if end - start < min_duration:
            end = start + min_duration
        if i + 1 < len(cues) and end > cues[i + 1].start and cues[i + 1].start > start:
            end = max(cues[i + 1].start, start + 0.05)
        out.append(Cue(start, end, c.text))
    return out


def transcript_text(segments):
    return "\n".join(" ".join(s["text"].split()) for s in segments if s["text"].strip()) + "\n"


def cues_from_script_chunks(chunk_records, max_chars=42, max_lines=2):
    cues = []
    for rec in chunk_records:
        units = _split_text_units(" ".join(rec["text"].split()), max_chars, max_lines)
        for s, e, u in distribute(units, rec["start"], rec["end"]):
            cues.append(Cue(s, e, wrap_lines(u, max_chars, max_lines)))
    return fix_overlaps(cues)
