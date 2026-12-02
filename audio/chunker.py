import re

SENTENCE_END = re.compile(r"(?<=[.!?\u0964\u0965\u2026])\s+")
SOFT_BREAK = re.compile(r"(?<=[,;:\u2014])\s+")
WORD_RE = re.compile(r"\S+")


def split_paragraphs(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return []
    blocks = re.split(r"\n\s*\n", text)
    if len(blocks) == 1 and "\n" in blocks[0]:
        blocks = [b for b in blocks[0].split("\n")]
    paragraphs = []
    for b in blocks:
        joined = " ".join(line.strip() for line in b.split("\n") if line.strip())
        if joined:
            paragraphs.append(joined)
    return paragraphs


def split_sentences(text):
    parts = [p.strip() for p in SENTENCE_END.split(text) if p.strip()]
    return parts or [text.strip()]


def _split_long(sentence, max_chars):
    if len(sentence) <= max_chars:
        return [sentence]
    pieces = [p.strip() for p in SOFT_BREAK.split(sentence) if p.strip()]
    out = []
    cur = ""
    for p in pieces:
        if len(p) > max_chars:
            if cur:
                out.append(cur)
                cur = ""
            words = p.split()
            buf = ""
            for w in words:
                if buf and len(buf) + 1 + len(w) > max_chars:
                    out.append(buf)
                    buf = w
                else:
                    buf = (buf + " " + w).strip()
            if buf:
                cur = buf
            continue
        if cur and len(cur) + 1 + len(p) > max_chars:
            out.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur:
        out.append(cur)
    return out


def make_chunks(paragraph, max_chars):
    chunks = []
    cur = ""
    for sentence in split_sentences(paragraph):
        for piece in _split_long(sentence, max_chars):
            if cur and len(cur) + 1 + len(piece) > max_chars:
                chunks.append(cur)
                cur = piece
            else:
                cur = (cur + " " + piece).strip()
    if cur:
        chunks.append(cur)
    return chunks


def count_words(text):
    return len(WORD_RE.findall(text))


def estimate_seconds(text, language):
    words = count_words(text)
    wpm = 120.0 if language == "bn" else 150.0
    return words / wpm * 60.0


def format_duration(seconds):
    seconds = int(round(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
