"""Numbers spelled out before speech synthesis.

Chatterbox reads digits unreliably (seen: es "2500" → "200", it "16 video" → "1006"), and the Whisper
quality check usually misses it, because Whisper itself writes numbers as digits.
So the TTS gets text with numbers written as words, while the captions stay unchanged.
"""
import re

from num2words import num2words

SP = "[   ]"                       # space, no-break space, narrow no-break space
PERCENT = {"en": "percent", "es": "por ciento", "fr": "pour cent", "it": "per cento",
           "pt": "por cento", "ru": "процентов", "de": "Prozent"}
ABBR = {"ru": [(r"\bмлн\b\.?", "миллиона"), (r"\bтыс\.", "тысяч")],
        "en": [(r"\bK\b", " thousand")]}
DE_MONTHS = "Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"


def _number(lang: str) -> re.Pattern:
    if lang == "en":   # 2,547 / 1.7
        return re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{3})+(?!\d)|\d+)(?:\.(\d+))?(?!\w)")
    # other languages: thousands with a dot or space (2.547 / 2 547), decimals with a comma (1,7)
    return re.compile(rf"(?<![\w.,])(\d{{1,3}}(?:(?:\.|{SP})\d{{3}})+(?!\d)|\d+)(?:,(\d+))?(?!\w)")


N2W_LANG = {"pt": "pt_BR"}                  # Portuguese translations are Brazilian


def speakable(text: str, lang: str) -> str:
    nl = N2W_LANG.get(lang, lang)
    for pat, rep in ABBR.get(lang, []):
        text = re.sub(pat, rep, text)
    if lang == "de":   # "26. Oktober" → sechsundzwanzigsten Oktober
        text = re.sub(rf"\b(\d{{1,2}})\.{SP}({DE_MONTHS})\b",
                      lambda m: f"{num2words(int(m[1]), lang='de', to='ordinal')}n {m[2]}", text)

    def conv(m: re.Match) -> str:
        whole = re.sub(rf"[.,]|{SP}", "", m[1])
        frac = m[2]
        if frac:
            words = num2words(float(f"{whole}.{frac}"), lang=nl)
        elif lang == "en" and len(whole) == 4 and 1900 <= int(whole) <= 2099:
            words = num2words(int(whole), lang="en", to="year")
        else:
            words = num2words(int(whole), lang=nl)
        return words.replace(",", "")   # en: "two thousand, five hundred" makes a pause

    text = _number(lang).sub(conv, text)
    text = re.sub(rf"(\w){SP}?%", lambda m: f"{m[1]} {PERCENT.get(lang, '%')}", text)
    return re.sub(r"(^|[.!?]\s+)(\w)", lambda m: m[1] + m[2].upper(), text)  # "0. 15" → "zero. Fifteen"


if __name__ == "__main__":
    import sys
    for line in sys.stdin.read().splitlines():
        lang, _, t = line.partition("\t")
        print(f"{lang}\t{speakable(t, lang)}")
