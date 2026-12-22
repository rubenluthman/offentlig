"""This font's typed letters with marks, and the tolerances of the mark rules that several tests share."""


# base plus mark(s) with no precomposed code point; every mark must attach through GPOS
ATTACHING = ["F̀", "F̄", "M̀", "M̂", "M̆", "P̀", "P̄", "P̣", "d̂", "f̀", "f̄", "k̀", "k̂", "k̄", "k̇",
             "m̀", "m̂", "m̆", "p̀", "p̄", "p̣", "t̀", "t̄", "K̛", "T̛", "k̛", "t̛", "Ç̆", "ç̆", "ṭ̄", "Ḳ̄", "ḳ̄",
             "C̕", "c̕", "K̕", "k̕", "P̕", "p̕", "T̕", "t̕", "Č̕", "č̕", "L̥", "l̥", "R̥", "r̥", "L̥̄", "l̥̄", "R̥̄", "r̥̄",
             "H̱", "S̱", "s̱", "M̐", "m̐", "C̨̆", "c̨̆", "S̛̄", "s̛̄"]
# a second mark on an already accented letter must clear the first mark
STACKED = ["Û̄", "û̄", "ÿ́", "Ī́", "ī́", "Ê̄", "ê̄", "Ê̌", "ê̌"]
MARK_MARGIN = 40  # font units (2000 per em) of clear height under the second mark, the margin of the other mark rules
TOLERANCE = 1.5  # font units (2000 per em); source offsets are rounded to 0.001
