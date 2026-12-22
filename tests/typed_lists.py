"""The capitals that typed accents have to clear and the lowercase sequences of the languages in scope."""

CAPS = "TŤŦŢȚṪṬṮYÝŶŸẎỴỲỶȲỸVWẂŴẄẆẀ"
DIN = ["k̀", "k̂", "k̄", "k̇", "t̀", "t̄", "ç̆", "ṭ̄", "ḳ̄", "c̨̆", "s̛̄", "l̥̄", "r̥̄", "d̂", "f̀", "f̄", "m̀", "m̂", "m̆",
       "p̀", "p̄", "k̛", "t̛", "c̕", "k̕", "t̕", "p̕", "č̕", "l̥", "r̥", "m̐", "s̱", "p̣", "û̄", "ê̄", "ê̌", "ī́", "ÿ́"]
YORUBA = [b + m for b in "ẹọṣ" for m in "\u0300\u0301\u0304"] + ["m̀", "m̄"]
IGBO = [b + m for b in "ịọụ" for m in "\u0300\u0301\u0304"]
LITHUANIAN = [b + m for b in "ąęįų" for m in "\u0300\u0301\u0303\u0304"] + [b + m for b in "ė" for m in "\u0301\u0303\u0304"]
SCOPE = DIN + YORUBA + IGBO + LITHUANIAN
