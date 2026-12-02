import difflib
import unicodedata


def norm_token(tok):
    out = []
    for ch in tok.lower():
        cat = unicodedata.category(ch)
        if cat[0] in ("L", "N", "M"):
            out.append(ch)
    return "".join(out)


def segments_to_asr_words(segments):
    words = []
    for seg in segments:
        w = seg.get("words") or []
        if w:
            for x in w:
                token = x["word"].strip()
                if token:
                    words.append({"word": token, "start": float(x["start"]), "end": float(x["end"])})
            continue
        tokens = seg["text"].split()
        if not tokens:
            continue
        start, end = float(seg["start"]), float(seg["end"])
        total = sum(max(len(t), 1) for t in tokens)
        t0 = start
        for t in tokens:
            d = (end - start) * max(len(t), 1) / total
            words.append({"word": t, "start": t0, "end": t0 + d})
            t0 += d
    return words


def align_tokens(spoken_tokens, asr_words, total_duration=None):
    n = len(spoken_tokens)
    if n == 0:
        return [], 0.0
    a = [norm_token(t) for t in spoken_tokens]
    b = [norm_token(w["word"]) for w in asr_words]
    idx_a = [i for i, t in enumerate(a) if t]
    idx_b = [j for j, t in enumerate(b) if t]
    sm = difflib.SequenceMatcher(None, [a[i] for i in idx_a], [b[j] for j in idx_b], autojunk=False)
    anchors = {}
    matched = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                ai = idx_a[i1 + k]
                bj = idx_b[j1 + k]
                anchors[ai] = (asr_words[bj]["start"], asr_words[bj]["end"])
                matched += 1
        elif tag == "replace" and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1):
                ai = idx_a[i1 + k]
                bj = idx_b[j1 + k]
                anchors[ai] = (asr_words[bj]["start"], asr_words[bj]["end"])
    ratio = matched / max(len(idx_a), 1)
    if asr_words:
        first_start = asr_words[0]["start"]
        last_end = asr_words[-1]["end"]
    else:
        first_start, last_end = 0.0, float(total_duration or 0.0)
    if total_duration:
        last_end = max(last_end, 0.0)
    times = [None] * n
    known = sorted(anchors)
    for i in known:
        times[i] = anchors[i]
    prev_end = first_start
    pos = 0
    while pos < n:
        if times[pos] is not None:
            prev_end = times[pos][1]
            pos += 1
            continue
        run_start = pos
        while pos < n and times[pos] is None:
            pos += 1
        nxt_start = times[pos][0] if pos < n else max(last_end, prev_end)
        lo = prev_end
        hi = max(nxt_start, lo)
        run = list(range(run_start, pos))
        weights = [max(len(spoken_tokens[i]), 1) for i in run]
        total = sum(weights)
        t = lo
        for i, w in zip(run, weights):
            d = (hi - lo) * w / total
            times[i] = (t, t + d)
            t += d
        prev_end = hi
    return times, ratio
