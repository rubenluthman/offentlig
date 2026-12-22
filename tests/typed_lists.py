"""The capitals that typed accents have to clear, the lowercase sequences of the languages in scope, and the typed forms that share the
kerning of an encoded letter."""
import re

CAPS = "TŤŦŢȚṪṬṮYÝŶŸẎỴỲỶȲỸVWẂŴẄẆẀ"
DIN = ["k̀", "k̂", "k̄", "k̇", "t̀", "t̄", "ç̆", "ṭ̄", "ḳ̄", "c̨̆", "s̛̄", "l̥̄", "r̥̄", "d̂", "f̀", "f̄", "m̀", "m̂", "m̆",
       "p̀", "p̄", "k̛", "t̛", "c̕", "k̕", "t̕", "p̕", "č̕", "l̥", "r̥", "m̐", "s̱", "p̣", "û̄", "ê̄", "ê̌", "ī́", "ÿ́"]
YORUBA = [b + m for b in "ẹọṣ" for m in "\u0300\u0301\u0304"] + ["m̀", "m̄"]
IGBO = [b + m for b in "ịọụ" for m in "\u0300\u0301\u0304"]
LITHUANIAN = [b + m for b in "ąęįų" for m in "\u0300\u0301\u0303\u0304"] + [b + m for b in "ė" for m in "\u0301\u0303\u0304"]
SCOPE = DIN + YORUBA + IGBO + LITHUANIAN

FLOOR = 30  # outline distance between a capital and a typed mark (K19)
# `cv04` and `ss03` alone: the rules list the alternate base forms with the matching capitals, so each option needs its own run.
FEATURES = {
    "default": {},
    "cv04": {"cv04": True},
    "ss03": {"ss03": True},
    "all": {"cv04": True, "ss03": True, "ss01": True, "ss02": True},
}

# A typed `i` with a mark above stands like the encoded letter with that mark: after any glyph, and after the capitals.
TYPED_ON_THE_RIGHT = [
    (base + mark, precomposed)
    for base in "ịɨ"
    for mark, precomposed in (("̆", "ĭ"), ("̈", "ï"), ("̌", "ǐ"))
]
TYPED_I = {"ị̃": "ĩ", "ị̄": "ī", "ɨ̃": "ĩ", "ɨ̄": "ī", "ị̏": "ȉ", "ɨ̏": "ȉ"}

HELPER = re.compile(r"\.(tk\d\d)$")  # a helper capital: `T.tk01`
