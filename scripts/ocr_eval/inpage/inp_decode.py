"""Decode the text of an InPage 2 file (.inp) to Unicode.

An InPage 2 file is an OLE compound file; the text is in the stream "InPage100". Every letter is the byte 0x04 followed by
one code byte. The code table comes from KamalAbdali/InpageToUnicode (src/InpToUni.c, array unicodebyte and the special
cases of writeUnicode); that file is read at run time and is not copied into this repository (no license file found).
Code c maps to U+0600 + unicodebyte[c], except the special cases below. Other bytes are style and layout records: a run of
0x04 pairs is one text run; byte 0x0D is a paragraph end.

Known features of the output: the Gojri small v is its own code (U+063B after the letter); decode() turns ن+U+063B
into ݩ (U+0769) and ل+U+063B into ڵ (U+06B5), so the text already uses ݩ (U+0769) and expects U+0769 in later fixes.
Other U+063B codes stay for the truth fixes in score_inp.py to drop. Digit runs are stored reversed, medial yeh is
stored as ے, the Allah ligature is U+FDF2, alef madda is alef + U+0653. Pictures (here: the Arabic verses) are
separate streams and give no text.
Run: py -3 -X utf8 scripts/ocr_eval/inpage/inp_decode.py <file.inp> <InpToUni.c> <out.txt>
"""
import re
import sys

import olefile

SPECIAL = {0x09: "\t", 0x0A: "\n", 0x0B: "\n", 0x0C: "\n", 0x0D: "\n", 0x20: " ", 0x3A: "\u065E", 0xCB: "\uFDF2",
           0xDA: "!", 0xDB: "}", 0xDC: "{", 0xDD: "$", 0xDF: "/", 0xE0: "\u2026", 0xE1: ")", 0xE2: "(", 0xE3: "*",
           0xE4: "+", 0xE9: ":", 0xEB: "\u00D7", 0xEC: "=", 0xEF: "\u00F7", 0xF5: "\u2212", 0xF6: "\uFDFA", 0xFA: "]",
           0xFB: "[", 0xFC: ".", 0xFD: "\u2018", 0xFE: "\u2019"}


def code_table(c_source):
    src = open(c_source, encoding="latin1").read()
    tbl = re.search(r"unicodebyte\[256\] = \s*\{(.*?)\};", src, re.S).group(1)
    tbl = re.sub(r"/\*.*?\*/|//[^\n]*", "", tbl)
    ub = [int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", tbl)]
    assert len(ub) == 256, len(ub)
    return ub


def decode(stream, ub):
    out, i = [], 0
    while i < len(stream) - 1:
        if stream[i] == 4:
            c = stream[i + 1]
            out.append(SPECIAL.get(c, chr(0x0600 + ub[c])))
            i += 2
        else:
            if stream[i] == 0x0D:
                out.append("\n")
            elif out and out[-1] != "\x00":
                out.append("\x00")  # a break between text runs
            i += 1
    runs = [r for r in "".join(out).split("\x00") if len(r.strip()) > 1]
    text = "\n".join(runs)
    return text.replace("ن\u063B", "\u0769").replace("ل\u063B", "ڵ")


def main():
    inp, c_source, out = sys.argv[1:4]
    stream = olefile.OleFileIO(inp).openstream("InPage100").read()
    text = decode(stream, code_table(c_source))
    open(out, "w", encoding="utf-8").write(text)
    print(f"{len(text)} characters, {len(text.split())} words")


if __name__ == "__main__":
    main()
