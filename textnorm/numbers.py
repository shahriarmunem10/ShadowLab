ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SCALES = [(10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (10 ** 3, "thousand")]
ORD_SPECIAL = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}


def _below_100(n):
    if n < 20:
        return ONES[n]
    t, o = divmod(n, 10)
    return TENS[t] if o == 0 else f"{TENS[t]} {ONES[o]}"


def _below_1000(n):
    h, r = divmod(n, 100)
    parts = []
    if h:
        parts.append(f"{ONES[h]} hundred")
    if r:
        parts.append(_below_100(r))
    return " ".join(parts)


def en_cardinal(n):
    if n < 0:
        return "minus " + en_cardinal(-n)
    if n == 0:
        return "zero"
    if n >= 10 ** 15:
        return " ".join(ONES[int(d)] for d in str(n))
    parts = []
    for value, name in SCALES:
        q, n = divmod(n, value)
        if q:
            parts.append(f"{_below_1000(q)} {name}")
    if n:
        parts.append(_below_1000(n))
    return " ".join(parts)


def en_ordinal(n):
    words = en_cardinal(n).split(" ")
    last = words[-1]
    if last in ORD_SPECIAL:
        words[-1] = ORD_SPECIAL[last]
    elif last.endswith("y"):
        words[-1] = last[:-1] + "ieth"
    else:
        words[-1] = last + "th"
    return " ".join(words)


def en_year(n):
    if n < 1100 or n > 2099:
        return en_cardinal(n)
    if 2000 <= n <= 2009:
        return en_cardinal(n)
    a, b = divmod(n, 100)
    if b == 0:
        return f"{en_cardinal(a)} hundred"
    if b < 10:
        return f"{en_cardinal(a)} oh {ONES[b]}"
    return f"{en_cardinal(a)} {_below_100(b)}"


def en_decade(n):
    base = en_year(n)
    words = base.split(" ")
    last = words[-1]
    if last.endswith("y"):
        words[-1] = last[:-1] + "ies"
    elif last.endswith("hundred") or last == "thousand":
        words[-1] = last + "s"
    else:
        words[-1] = last + "s"
    return " ".join(words)


def en_digits(s):
    return " ".join(ONES[int(d)] for d in s if d.isdigit())


BN_DIGITS = "০১২৩৪৫৬৭৮৯"
BN_UNDER_100 = [
    "শূন্য", "এক", "দুই", "তিন", "চার", "পাঁচ", "ছয়", "সাত", "আট", "নয়",
    "দশ", "এগারো", "বারো", "তেরো", "চৌদ্দ", "পনেরো", "ষোল", "সতেরো", "আঠারো", "উনিশ",
    "বিশ", "একুশ", "বাইশ", "তেইশ", "চব্বিশ", "পঁচিশ", "ছাব্বিশ", "সাতাশ", "আটাশ", "ঊনত্রিশ",
    "ত্রিশ", "একত্রিশ", "বত্রিশ", "তেত্রিশ", "চৌত্রিশ", "পঁয়ত্রিশ", "ছত্রিশ", "সাঁইত্রিশ", "আটত্রিশ", "ঊনচল্লিশ",
    "চল্লিশ", "একচল্লিশ", "বিয়াল্লিশ", "তেতাল্লিশ", "চুয়াল্লিশ", "পঁয়তাল্লিশ", "ছেচল্লিশ", "সাতচল্লিশ", "আটচল্লিশ", "ঊনপঞ্চাশ",
    "পঞ্চাশ", "একান্ন", "বায়ান্ন", "তিপ্পান্ন", "চুয়ান্ন", "পঞ্চান্ন", "ছাপ্পান্ন", "সাতান্ন", "আটান্ন", "ঊনষাট",
    "ষাট", "একষট্টি", "বাষট্টি", "তেষট্টি", "চৌষট্টি", "পঁয়ষট্টি", "ছেষট্টি", "সাতষট্টি", "আটষট্টি", "ঊনসত্তর",
    "সত্তর", "একাত্তর", "বাহাত্তর", "তিয়াত্তর", "চুয়াত্তর", "পঁচাত্তর", "ছিয়াত্তর", "সাতাত্তর", "আটাত্তর", "ঊনআশি",
    "আশি", "একাশি", "বিরাশি", "তিরাশি", "চুরাশি", "পঁচাশি", "ছিয়াশি", "সাতাশি", "অষ্টাশি", "ঊননব্বই",
    "নব্বই", "একানব্বই", "বিরানব্বই", "তিরানব্বই", "চুরানব্বই", "পঁচানব্বই", "ছিয়ানব্বই", "সাতানব্বই", "আটানব্বই", "নিরানব্বই",
]
BN_HUNDREDS = ["", "একশো", "দুইশো", "তিনশো", "চারশো", "পাঁচশো", "ছয়শো", "সাতশো", "আটশো", "নয়শো"]


def bn_to_ascii(s):
    return "".join(str(BN_DIGITS.index(c)) if c in BN_DIGITS else c for c in s)


def bn_cardinal(n):
    if n == 0:
        return BN_UNDER_100[0]
    if n >= 10 ** 14:
        return " ".join(BN_UNDER_100[int(d)] for d in str(n))
    parts = []
    crore, n = divmod(n, 10 ** 7)
    if crore:
        parts.append(f"{bn_cardinal(crore)} কোটি")
    lakh, n = divmod(n, 10 ** 5)
    if lakh:
        parts.append(f"{BN_UNDER_100[lakh]} লাখ")
    thousand, n = divmod(n, 1000)
    if thousand:
        parts.append(f"{BN_UNDER_100[thousand]} হাজার")
    hundred, n = divmod(n, 100)
    if hundred:
        parts.append(BN_HUNDREDS[hundred])
    if n:
        parts.append(BN_UNDER_100[n])
    return " ".join(parts)


def bn_digits(s):
    return " ".join(BN_UNDER_100[int(d)] for d in s if d.isdigit())
