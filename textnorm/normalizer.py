import json
import re
from dataclasses import dataclass
from pathlib import Path

from textnorm import numbers as nb

TITLE_ABBR = {"dr": "Doctor", "mr": "Mister", "mrs": "Missus", "ms": "Miss", "prof": "Professor", "st": "Saint", "jr": "Junior", "sr": "Senior", "vs": "versus", "gen": "General", "col": "Colonel", "capt": "Captain", "lt": "Lieutenant", "sgt": "Sergeant", "rev": "Reverend"}
OTHER_ABBR = {"etc": "et cetera", "approx": "approximately", "e.g": "for example", "i.e": "that is", "a.m": "A M", "p.m": "P M", "u.s": "U S", "u.k": "U K", "dept": "department", "est": "established"}
UNITS = {
    "km": ("kilometer", "kilometers"), "kg": ("kilogram", "kilograms"), "cm": ("centimeter", "centimeters"),
    "mm": ("millimeter", "millimeters"), "mph": ("mile per hour", "miles per hour"), "kph": ("kilometer per hour", "kilometers per hour"),
    "ft": ("foot", "feet"), "lb": ("pound", "pounds"), "lbs": ("pounds", "pounds"), "hz": ("hertz", "hertz"),
    "khz": ("kilohertz", "kilohertz"), "mhz": ("megahertz", "megahertz"), "ghz": ("gigahertz", "gigahertz"),
    "gb": ("gigabyte", "gigabytes"), "mb": ("megabyte", "megabytes"), "tb": ("terabyte", "terabytes"), "kb": ("kilobyte", "kilobytes"),
    "km/h": ("kilometer per hour", "kilometers per hour"), "m/s": ("meter per second", "meters per second"),
    "\u00b0c": ("degree Celsius", "degrees Celsius"), "\u00b0f": ("degree Fahrenheit", "degrees Fahrenheit"),
}
MAGNITUDES = {"hundred", "thousand", "million", "billion", "trillion"}
CURRENCY = {"$": ("dollar", "dollars", "cent", "cents"), "\u00a3": ("pound", "pounds", "penny", "pence"), "\u20ac": ("euro", "euros", "cent", "cents")}
YEAR_PREV = {"in", "since", "from", "until", "till", "by", "during", "year", "of", "circa", "before", "after", "early", "late", "mid", "to", "and", "between", "around", "through"}
LEAD = re.compile(r"^([\(\[\"'\u201c\u2018]*)(.*?)([\)\]\"'\u201d\u2019.,;:!?\u2026\u2014]*)$", re.S)
NUM = re.compile(r"^\d[\d,]*(?:\.\d+)?$")


@dataclass
class Unit:
    start: int
    end: int
    spoken: str


@dataclass
class NormResult:
    tokens: list
    units: list
    spoken_text: str

    def spoken_tokens(self):
        return self.spoken_text.split()

    def unit_of_spoken_token(self):
        out = []
        for ui, u in enumerate(self.units):
            out.extend([ui] * len(u.spoken.split()))
        return out


def load_lexicon(path):
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {str(k).lower(): str(v) for k, v in data.items() if str(k).strip()}
    except Exception:
        return {}


def save_lexicon(path, lexicon):
    Path(path).write_text(json.dumps(lexicon, indent=2, ensure_ascii=False), encoding="utf-8")


def _num_value(s):
    return int(s.replace(",", ""))


def _plural_unit(value, forms):
    return forms[0] if value == 1 else forms[1]


def _en_number_words(core, prev_word, next_word):
    s = core.replace(",", "")
    if "." in s:
        whole, frac = s.split(".", 1)
        return f"{nb.en_cardinal(int(whole or 0))} point {nb.en_digits(frac)}"
    n = int(s)
    if len(s) == 4 and 1100 <= n <= 2099 and "," not in core and (prev_word in YEAR_PREV or next_word in ("", None) and prev_word in YEAR_PREV):
        return nb.en_year(n)
    return nb.en_cardinal(n)


def _core_en(core, prev_word, next_word, lex):
    low = core.lower()
    if low in lex:
        return lex[low], 0
    if low in TITLE_ABBR:
        return TITLE_ABBR[low], 0
    if low in OTHER_ABBR:
        return OTHER_ABBR[low], 0
    if core in ("&",):
        return "and", 0
    m = re.match(r"^([$\u00a3\u20ac])(\d[\d,]*(?:\.\d+)?)$", core)
    if m:
        sym, amount = m.groups()
        forms = CURRENCY[sym]
        if next_word and next_word.lower().strip(".,;:!?") in MAGNITUDES:
            n = _en_number_words(amount, "", "")
            return f"{n} {next_word.lower().strip('.,;:!?')} {forms[1]}", 1
        if "." in amount:
            whole, frac = amount.replace(",", "").split(".", 1)
            w = int(whole or 0)
            c = int((frac + "0")[:2])
            text = f"{nb.en_cardinal(w)} {_plural_unit(w, forms[:2])}"
            if c:
                text += f" {nb.en_cardinal(c)} {_plural_unit(c, forms[2:])}"
            return text, 0
        v = _num_value(amount)
        return f"{nb.en_cardinal(v)} {_plural_unit(v, forms[:2])}", 0
    m = re.match(r"^(\d[\d,]*(?:\.\d+)?)%$", core)
    if m:
        return f"{_en_number_words(m.group(1), '', '')} percent", 0
    m = re.match(r"^(\d+)(st|nd|rd|th)$", low)
    if m:
        return nb.en_ordinal(int(m.group(1))), 0
    m = re.match(r"^(\d{4})s$", low)
    if m and 1900 <= int(m.group(1)) <= 2090:
        return nb.en_decade(int(m.group(1))), 0
    m = re.match(r"^(\d{1,2}):(\d{2})$", core)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        if mi == 0:
            return f"{nb.en_cardinal(h)} o'clock", 0
        if mi < 10:
            return f"{nb.en_cardinal(h)} oh {nb.en_cardinal(mi)}", 0
        return f"{nb.en_cardinal(h)} {nb.en_cardinal(mi)}", 0
    m = re.match(r"^(\d{4})[\u2013-](\d{4})$", core)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return f"{nb.en_year(a)} to {nb.en_year(b)}", 0
    m = re.match(r"^(\d[\d,]*)[\u2013-](\d[\d,]*)$", core)
    if m:
        return f"{nb.en_cardinal(_num_value(m.group(1)))} to {nb.en_cardinal(_num_value(m.group(2)))}", 0
    m = re.match(r"^(\d[\d,]*(?:\.\d+)?)(km/h|m/s|km|kg|cm|mm|mph|kph|ft|lbs|lb|hz|khz|mhz|ghz|gb|mb|tb|kb|\u00b0c|\u00b0f)$", low)
    if m:
        num, unit = m.groups()
        val = float(num.replace(",", ""))
        return f"{_en_number_words(num, '', '')} {_plural_unit(val, UNITS[unit])}", 0
    m = re.match(r"^\d[\d,]*(?:\.\d+)?$", core)
    if m:
        nxt = (next_word or "").lower().strip(".,;:!?")
        if nxt in UNITS and nxt in ("km", "kg", "cm", "mm", "mph", "kph", "ft", "lb", "lbs", "hz", "khz", "mhz", "ghz", "gb", "mb", "tb", "kb"):
            val = float(core.replace(",", ""))
            return f"{_en_number_words(core, '', '')} {_plural_unit(val, UNITS[nxt])}", 1
        return _en_number_words(core, prev_word, next_word), 0
    m = re.match(r"^#(\d+)$", core)
    if m:
        return f"number {nb.en_cardinal(int(m.group(1)))}", 0
    m = re.match(r"^([A-Za-z]+)-(\d+)$", core)
    if m:
        return f"{m.group(1)} {nb.en_cardinal(int(m.group(2)))}", 0
    m = re.match(r"^(\d+)([A-Za-z]{1,2})$", core)
    if m:
        return f"{nb.en_cardinal(int(m.group(1)))} {m.group(2)}", 0
    return core, 0


def _core_bn(core, prev_word, next_word, lex):
    low = core.lower()
    if low in lex:
        return lex[low], 0
    s = nb.bn_to_ascii(core)
    m = re.match(r"^([$\u09f3])(\d[\d,]*(?:\.\d+)?)$", s)
    if m:
        sym, amount = m.groups()
        word = "ডলার" if sym == "$" else "টাকা"
        return f"{_bn_number(amount)} {word}", 0
    m = re.match(r"^(\d[\d,]*(?:\.\d+)?)%$", s)
    if m:
        return f"{_bn_number(m.group(1))} শতাংশ", 0
    if NUM.match(s):
        return _bn_number(s), 0
    m = re.match(r"^(\d[\d,]*)[\u2013-](\d[\d,]*)$", s)
    if m:
        return f"{nb.bn_cardinal(_num_value(m.group(1)))} থেকে {nb.bn_cardinal(_num_value(m.group(2)))}", 0
    if core == "&":
        return "এবং", 0
    return core, 0


def _bn_number(s):
    s = s.replace(",", "")
    if "." in s:
        whole, frac = s.split(".", 1)
        return f"{nb.bn_cardinal(int(whole or 0))} দশমিক {nb.bn_digits(frac)}"
    return nb.bn_cardinal(int(s))


def normalize(text, language="en", lexicon=None, enabled=True):
    tokens = text.split()
    lex = lexicon or {}
    units = []
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if tok.startswith("[") and tok.endswith("]"):
            units.append(Unit(i, i + 1, tok))
            i += 1
            continue
        m = LEAD.match(tok)
        lead, core, trail = m.groups() if m else ("", tok, "")
        if not core:
            units.append(Unit(i, i + 1, tok))
            i += 1
            continue
        prev_word = re.sub(r"[^\w]", "", tokens[i - 1]).lower() if i else ""
        nxt = tokens[i + 1] if i + 1 < n else None
        low = core.lower()
        if not enabled:
            if low in lex:
                spoken, extra = lex[low], 0
            else:
                spoken, extra = core, 0
        elif language == "bn":
            spoken, extra = _core_bn(core, prev_word, nxt, lex)
        else:
            spoken, extra = _core_en(core, prev_word, nxt, lex)
            if low in TITLE_ABBR and trail.startswith("."):
                trail = trail[1:]
        if extra:
            last = tokens[i + extra]
            lm = LEAD.match(last)
            trail = lm.group(3) if lm else ""
        out = f"{lead}{spoken}{trail}" if spoken != core or extra else tok
        units.append(Unit(i, i + 1 + extra, out))
        i += 1 + extra
    spoken_text = " ".join(u.spoken for u in units)
    return NormResult(tokens, units, spoken_text)


def original_words(result, spoken_times):
    unit_of = result.unit_of_spoken_token()
    spans = {}
    for si, ui in enumerate(unit_of):
        if si >= len(spoken_times):
            break
        t = spoken_times[si]
        if ui in spans:
            spans[ui] = (min(spans[ui][0], t[0]), max(spans[ui][1], t[1]))
        else:
            spans[ui] = (t[0], t[1])
    words = []
    for ui, u in enumerate(result.units):
        span = spans.get(ui)
        if span is None:
            continue
        toks = result.tokens[u.start:u.end]
        total = sum(max(len(t), 1) for t in toks)
        t0 = span[0]
        for k, t in enumerate(toks):
            d = (span[1] - span[0]) * max(len(t), 1) / total
            words.append({"word": t, "start": t0, "end": t0 + d})
            t0 += d
    return words


def original_text_for_chunks(result, chunk_texts):
    unit_of = result.unit_of_spoken_token()
    out = []
    pos = 0
    used = set()
    for chunk in chunk_texts:
        count = len(chunk.split())
        seg = unit_of[pos:pos + count]
        pos += count
        uis = []
        for ui in seg:
            if ui not in used:
                used.add(ui)
                uis.append(ui)
        text = " ".join(" ".join(result.tokens[result.units[ui].start:result.units[ui].end]) for ui in uis)
        out.append(text)
    return out
