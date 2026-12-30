# How text engines draw the font

The font gives each letter its outline, its place and its kerning; the program that shows the text decides whether to use them. This page says where such programs draw Offentlig Sans another way than the font asks, and what to do about it.

## What to know when you set text

| Where | What you see | Why | What to do |
| --- | --- | --- | --- |
| Every browser, in a box with `overflow: hidden` and the normal line height | The hook of typed `y̨` loses its lowest part | The line box ends 450 units (0.225 em) under the baseline and the hook 638 units (0.319 em), so CSS cuts it. A box that cuts nothing shows the whole hook, in a tight line too | A bottom padding of 0.1 em, or a line height of 1.4 |
| Safari 27.3 | The gap between a space and the next letter is up to 0.03 em wider than the font asks, as in `A V`, most in Thin | Safari leaves out the kerning between a space and the letter after it; Chrome applies it. `text-rendering` and `font-kerning` do not change that | Nothing: the kerning between letters is right |
| Safari 27.2 and older | Some typed marks stand outside their letter when the text has letter spacing, or is bold without a bold font | A fault in the engine, fixed in [Safari 27.3](https://developer.apple.com/documentation/safari-release-notes/safari-27_3-release-notes) (186013305) | Load the bold file or the variable font, and set no letter spacing on text with typed marks |
| Windows programs that draw through GDI, mostly older ones | `AV` and `To` stand apart, `ff` is two letters, and the hyphen between capitals stays low, as in `T-V` | GDI sets text without typed marks letter by letter, with no kerning (`kern`), ligatures (`liga`) or other forms (`calt`). Text with typed marks is drawn right | Nothing in the font can change it. A program that draws through DirectWrite shows the text as the font asks |

Edge, Chrome and Firefox on Windows, and DirectWrite, draw every text of the test page as the font asks in all 18 static styles, the cut hook in the first row apart.

A program that draws text without the font's mark positions (`mark`, `mkmk`) puts typed marks in the wrong place. The precomposed letters, such as `å` and `ế`, need no mark positions.

## The test page

[engines.html](engines.html) holds the texts that show such faults: the letter and mark sequences of DIN 91379, other letters with typed marks, kerned pairs, dashes and spaces, letter spacing, bold made by the engine, and `y̨` in a tight line and in a box that cuts its content. It reads the fonts from `fonts/`, so run `make build` first. `engines.html#BlackItalic/2` shows the third screenful of Black Italic, and `engines.html#BlackItalic/2/variable` the same from the variable font.

`scripts/engine_check.py` compares a picture of each screenful with the outlines in the font file and names only what differs: a letter or mark that is missing, one that moved, a hook that is cut, a line height that changed. Its first lines list the ways to take the pictures. On macOS, with the engine of Safari:

```bash
swiftc -o build/webkit_shots scripts/WebKitShots.swift
build/webkit_shots . build/engines $(venv/bin/python scripts/engine_check.py places)
venv/bin/python scripts/engine_check.py compare build/engines
```

The workflow [engines.yml](../.github/workflows/engines.yml), started by hand, does the same on Windows: in Edge, Chrome and Firefox, and through GDI and DirectWrite, which older and newer Windows programs draw with.
