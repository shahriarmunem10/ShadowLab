import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from subtitles.align import align_tokens, segments_to_asr_words
from subtitles.srt import cues_from_words, to_vtt, Cue
from textnorm import numbers as nb
from textnorm.normalizer import normalize, original_text_for_chunks, original_words


def run():
    assert nb.en_cardinal(1969) == "one thousand nine hundred sixty nine"
    assert nb.en_year(1969) == "nineteen sixty nine"
    assert nb.en_year(2026) == "twenty twenty six"
    assert nb.en_year(2005) == "two thousand five"
    assert nb.en_ordinal(21) == "twenty first"
    assert nb.en_decade(1960) == "nineteen sixties"
    assert nb.bn_cardinal(1971) == "এক হাজার নয়শো একাত্তর"
    assert nb.bn_cardinal(250000) == "দুই লাখ পঞ্চাশ হাজার"
    assert nb.bn_to_ascii("২০২৬") == "2026"
    text = "In 1969, Dr. Smith paid $5 million for 3 km of the 21st-century 50% plan, and 2,500 people in the 1990s watched [laugh] it."
    r = normalize(text, "en")
    print(r.spoken_text)
    assert "nineteen sixty nine," in r.spoken_text
    assert "Doctor Smith" in r.spoken_text
    assert "five million dollars" in r.spoken_text
    assert "three kilometers" in r.spoken_text
    assert "fifty percent" in r.spoken_text
    assert "two thousand five hundred" in r.spoken_text
    assert "nineteen nineties" in r.spoken_text
    assert "[laugh]" in r.spoken_text
    lex = {"nasa": "Nasa"}
    r2 = normalize("NASA launched it.", "en", lex)
    assert r2.spoken_text.startswith("Nasa launched")
    rb = normalize("১৯৭১ সালে ৫০% মানুষ।", "bn")
    print(rb.spoken_text)
    assert "এক হাজার নয়শো একাত্তর" in rb.spoken_text and "শতাংশ" in rb.spoken_text

    spoken = r.spoken_tokens()
    asr = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.35} for i, w in enumerate(spoken)]
    asr[1] = {"word": "1969,", "start": 0.4, "end": 0.75}
    times, ratio = align_tokens(spoken, asr)
    assert len(times) == len(spoken) and ratio > 0.7, ratio
    words = original_words(r, times)
    assert len(words) == len(r.tokens)
    assert words[0]["word"] == "In" and words[1]["word"] == "1969,"
    assert all(words[i]["start"] <= words[i + 1]["start"] + 1e-6 for i in range(len(words) - 1))
    cues = cues_from_words(words, 42, 2, 6.0)
    print([c.text for c in cues][:3])
    assert "1969" in cues[0].text
    vtt = to_vtt([Cue(0.0, 1.5, "Hello")])
    assert vtt.startswith("WEBVTT") and "00:00:00.000 --> 00:00:01.500" in vtt
    chunks = ["In nineteen sixty nine, Doctor Smith paid five million dollars for", "three kilometers of the"]
    originals = original_text_for_chunks(r, chunks)
    print(originals)
    assert originals[0].startswith("In 1969, Dr. Smith")
    segs = [{"start": 0.0, "end": 4.0, "text": "hello brave new world", "words": []}]
    w = segments_to_asr_words(segs)
    assert len(w) == 4 and abs(w[-1]["end"] - 4.0) < 1e-6
    t2, ratio2 = align_tokens("hello brave new world".split(), w)
    assert ratio2 == 1.0
    print("TEXTNORM/ALIGN OK")


if __name__ == "__main__":
    run()
