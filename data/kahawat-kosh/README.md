---
pretty_name: Gojri Kahawat Kosh (proverbs and idioms)
language:
  - gju
  - en
license: other
license_name: derivative-of-copyrighted-book
license_link: LICENSE.md
task_categories:
  - text-generation
  - other
tags:
  - gojri
  - gujari
  - gju
  - nastaliq
  - perso-arabic
  - proverbs
  - idioms
  - ocr
  - low-resource
size_categories:
  - 1K<n<10K
configs:
  - config_name: default
    data_files:
      - split: train
        path: entries.jsonl
---

# Gojri Kahawat Kosh: proverbs and idioms as text

Gojri (Gujari, ISO 639-3: `gju`) proverbs, idioms, riddles and rhymes with their explanations, read from a printed book
by OCR. **Machine OCR with errors. A Gojri speaker checked only a small part.**

## Source

> Rafique Anjum (Dr.). *Gojri Kahawat Kosh* (گوجری کہاوت کوش), enlarged edition. Subtitle: *A Directory of Gojri
> Quotations, Idioms, Phrases and Proverbs*. Jammu Kashmir Anjuman Taraqqi Gojri Adab. First edition 2004, second
> edition 2007.

The book states that all rights are reserved by the author. See [`LICENSE.md`](LICENSE.md).

The preface of the book says that it holds about two thousand entries. This table has 2,383 rows from 151 pages.

## Files and columns

`entries.jsonl` and `entries.tsv` hold the same 2,383 rows.

| Column | Meaning |
|---|---|
| `pdf_page` | Page of the PDF, counted from 1. The number printed on that page is `pdf_page` + 9. |
| `entry` | Position of the entry on the page, counted from 1. |
| `idiom` | The proverb or idiom, with word spaces added by a program. |
| `idiom_as_read` | The same text without the added spaces. The letters are the same as in `idiom`. |
| `meaning` | The explanation, mostly in Gojri. 31 fields in the table also hold English. No spaces were added here. |
| `idiom_conf`, `meaning_conf` | OCR confidence (0 to 1) of the first read. It does not change when a field is fixed. |
| `speaker_checked` | Fields that a Gojri speaker checked one by one (221 idioms and 19 meanings). |

## How it was made

1. UTRNet-Large, an open Urdu OCR model, read each printed line. It was not trained on Gojri.
2. Short vowel marks and some other signs came from the glyphs inside the PDF.
3. Rules fixed two repeated errors: گ read in place of ک, and the shadda of اللّٰہ.
4. A Gojri speaker compared 41 suspect fields with the print and corrected them. The speaker also retyped 200 random
   idioms as words, with the letters corrected (221 checked idioms in all; one idiom is in both groups).
5. English text came from the text layer of the PDF, not from OCR.
6. Claude (an AI model) compared further details with the print: the reading order of the English text, and four
   places where the digit ۱ and the letter alef were swapped.
7. A character n-gram model (it learns which letter sequences usually have a space) added word spaces to 1,495 idioms.
   It did not touch the 221 checked idioms.

## Measured quality

Each number holds only for the rows that were tested. Where the speaker marked a row OK, the OCR text counts as the
truth, so the numbers are a little optimistic.

| What | Test rows | Result |
|---|---|---|
| Idiom letters | 199 random idioms checked by the speaker | 1.0% wrong (40 of 4,019 letters) |
| Idiom short vowel marks | the same 199 idioms | all marks right on 195 |
| Idiom word spaces | 100 idioms held back from the space model; 79 with all letters right | 95.0% of true spaces present; 90.9% of the spaces in the text are true; 45 of 79 idioms fully right |
| Added spaces only | the same 79 idioms | 85 of 106 added spaces right (80%) |
| Meaning letters | 30 random meanings from entries with a short vowel mark | 0.4% wrong (3 of 825 Arabic-script letters); 27 meanings with all letters right |

The letter, mark and space numbers describe the OCR text and the space model before the speaker's retyping. The 200
retyped idioms now hold the speaker's text, so the released table is a little better than these numbers on those rows.

The released space model also learned from the 100 test idioms, so we do not score the released spacing on them. The
space numbers come from the test of the same method before it saw those idioms.

## Known limits

- **Word spaces in `meaning` are often missing.** The print shows little or no gap between many words. The OCR text of
  idioms, before the space model, missed about 27 to 29 of every 100 spaces. We did not measure this for meanings.
- In `idiom`, about one added space in five is wrong.
- Entries can be merged or split wrongly. We did not measure this. 160 idioms have no colon, which can point to such a
  case or to the print.
- Some punctuation and brackets are wrong or unmatched.
- A few idioms start with a full stop (۔). The print has a dot there.
- Spaces follow the meaning of the words, not the gaps in the print. Spelling follows the print. Gojri has no agreed
  spelling.
- ك and ک are the same letter here. Do not treat them as different.

## Use

Non-commercial research and language preservation only. Do not treat this text as checked reference text. Cite the book
and this dataset. Corrections from Gojri speakers are very welcome:
[github.com/jaslam94/gojri-ai](https://github.com/jaslam94/gojri-ai).

This dataset comes from a personal, non-profit project. AI coding agents wrote most of its code and documentation under
the maintainer's direction.
