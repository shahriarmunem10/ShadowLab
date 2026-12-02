import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from audio.chunker import make_chunks, split_paragraphs
from subtitles.srt import parse_srt, segments_to_cues, to_srt


def run():
    text = "প্রথম অনুচ্ছেদ। এটি একটি পরীক্ষা।\n\nদ্বিতীয় অনুচ্ছেদে অনেক কথা আছে, যা ভেঙে ছোট করতে হবে। আরেকটি বাক্য।"
    paras = split_paragraphs(text)
    assert len(paras) == 2
    chunks = make_chunks(paras[1], 40)
    assert all(len(c) <= 45 for c in chunks), chunks
    print(chunks)
    assert split_paragraphs("a\nb\nc") == ["a", "b", "c"]
    segs = [{"start": 0.0, "end": 12.0, "text": "This is a long sentence that should be split into several subtitle cues because it is far too long for a single line on screen. And another one.", "words": []}]
    cues = segments_to_cues(segs, 42, 2, 6.0)
    assert len(cues) >= 2
    assert all(len(l) <= 42 for c in cues for l in c.text.split("\n")), [c.text for c in cues]
    back = parse_srt(to_srt(cues))
    assert len(back) == len(cues)
    print("TEXT/SRT OK", len(cues))


if __name__ == "__main__":
    run()
