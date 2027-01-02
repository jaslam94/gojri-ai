# Gojri AI

Resources and measurements to bring Gojri into language technology: printed-text OCR first, then speech
recognition (ASR) and a Gojri language model.

> [!IMPORTANT]
> ### Help check Gojri text: [gojriai.com](https://gojriai.com/)
> Gojri speakers can help on the **review site**. Pick a short task, compare each card with its picture, and fix the
> text. No technical skill is needed. Details: [Help us check Gojri text](#help-us-check-gojri-text).
>
> گوجری بولنے والے اس سائٹ پر گوجری متن چیک کر کے مدد کر سکتے ہیں۔

Gojri (Gujari, ISO 639-3 `gju`) is an Indo-Aryan language of the Gujjar communities of Jammu and Kashmir, Himachal
Pradesh, Azad Kashmir, Gilgit-Baltistan, Hazara and eastern Afghanistan. India's 2011 census counted about 1.2 million
speakers. Gojri is not in NLLB-200, and in August 2026 we found no Gojri model on Hugging Face. Most Gojri books are
printed in Nastaliq script with InPage-era fonts, and their PDFs do not give usable Unicode text: the glyphs map to
Private Use Area codes or to Latin letters. This project measures that problem and builds tools and data around it.

## About this project

Gojri AI is a personal, non-profit project for research and language preservation. **It is not for commercial use**
(see [License](#license)).

**AI does much of the work.** AI coding agents (Claude Code and Cursor) wrote most of the code and of this
documentation under the maintainer's direction. AI models also made much of the data: Gemini corrected and audited
the dictionary text; Gemini, Claude and Cursor Composer drafted the gold transcriptions, and Claude drafted the locked
test pages; UTRNet and Tesseract read the book pages; transliteration rules and Gemini made the lexicon's Nastaliq.
The maintainer, a native Gojri speaker, checks samples and decides spelling questions, but **most machine text has
not been checked by a person**.

**Accuracy.** We check numbers against the data and record every correction in [`LOG.md`](LOG.md). Even so, figures,
statements and data can contain errors, inconsistencies or outdated values. Each number in these documents holds only
under the conditions stated with it; reproduce it before you rely on it.

**Help wanted.** We welcome corrections and contributions, above all from Gojri speakers. The quickest way is the
[review site](https://gojriai.com/). You can also review the machine OCR text in
[`data/ocr-output/`](data/ocr-output/README.md). Every checked page becomes test data and helps us improve
and fine-tune the OCR. See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Help us check Gojri text

Gojri speakers can help check machine-read Gojri text on the review site: [gojriai.com](https://gojriai.com/).
No technical skill is needed. The site lists six tasks. Your work saves in the browser on your device, and you send a
file when you stop. See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Status (January 2027)

| Area | State |
|---|---|
| Catalog of 92 collected PDFs | Done: 18 duplicate files (3,662 pages) found by file hash and by page content and removed; 19,725 unique pages; 14,060 pages that need decode or OCR. `data/manifest.csv` |
| OCR benchmark | Done: 12 gold pages (1,791 words) written and checked by a native speaker. `data/gold/` |
| Gojri-English dictionary text | Published: 474 pages, 11,767 entry lines, from a font decode table, a Gemini correction pass and a corrected table merge. 200 lines were checked by the speaker; the rest is machine text. |
| Devanagari to Nastaliq lexicon | Published: 1,862 headwords, 50 checked by the speaker. `data/lexicon/` |
| OCR for clean printed Nastaliq | Works on born-digital print: see the results below. In December 2026 the line reader was also scored against the InPage source text of one more book: 3.25% letter error with the small v of ݩ and ڵ ignored, 4.28% with it. The locked test set (20 pages from 20 books) is built and waits for the speaker's text. Not yet tested on photographed scans. |
| Letters ݩ and ڵ in OCR | In test. UTRNet cannot write these two letters. A version with two added output rows cut letter error from 3.50% to 2.30% on the test pages of that book. The plain model stays in use until the speaker has checked the small v on the gold pages. |
| Short vowel marks | Taken from the PDF text layer of the NOORIN-font books. Tested on four books; the mark glyphs appear in about 30 books of the collection. In one later book (Gojri-Afsana) the method misses many small v marks that the print shows. |
| Word spacing | Partly solved for short Gojri idioms, open for prose and verse. On 200 Kahawat-Kosh idioms the OCR text misses 232 of 759 spaces (31%). A character n-gram inserter cut space errors from 116 to 52 on 100 locked idioms. On 98 random rows of two other books only 58% of the spaces it adds are right. Beam search with a character language model gave no useful gain (December 2026). |
| Language ID (Gojri or Urdu) | 78.4% accuracy on group cross-validation of free labels, but 76.1% on the speaker's tags of prose rows, below "always Gojri" (88.6%). Not usable on prose. |
| Machine OCR text for review | Published in `data/ocr-output/`: Kahawat-Kosh, Banjara, Dil-Darya and Gojri-Ghazal, mostly unchecked. Later fixes (گ and ک, اللّٰہ) are not yet in this export. A corrected Kahawat-Kosh table (2,383 entries, 221 idioms checked by the speaker) is built but not published. Four more books (649 pages) were read in December 2026; by our reading of the OCR text, only about 266 of those pages are Gojri (not a speaker check). That text is unchecked; only 120 sample rows of it are public, on the review site. |
| Public review site | Live at [gojriai.com](https://gojriai.com/) since December 2026 (own domain since 2 January 2027): six tasks where Gojri speakers check machine-read text. |
| ASR | Best: Meta Omnilingual ASR LLM-7B with no training on our data, 9.9% word error on the Common Voice Gujari test set. On 1,229 new clips of one new speaker (Common Voice 28.0, text not validated) the same model makes 31.1%; the cause is not known, and a check of 50 clips is pending. Fine-tuned on our split: Omnilingual LLM-1B 12.5%, Whisper-medium 18.3%, Whisper-small 22.7% (one run each). A test on recordings from outside Common Voice is built and waits for the recordings. |
| Language model | Not started. |

The dated history is in [`docs/TIMELINE.md`](docs/TIMELINE.md). The full experiment journal is [`LOG.md`](LOG.md).

## Main results

All OCR scores below are **Arabic-letter error**: Levenshtein distance over the Arabic-script letters only, with
short vowel marks, spaces and Latin text left out, and ك=ک, ه=ہ treated as equal, with the old noon small-v code
point folded to ݩ (U+0769) (ھ stays separate). We do not
report whole-line character error for the dictionary, because English is 87% of its characters and hides the Nastaliq
errors.

| Test | Result | Conditions | Details |
|---|---|---|---|
| UTRNet-Large, no training, on the Arabic parts of 200 random dictionary lines checked by the speaker | **2.1%** (seed 0); 2.0% to 2.2% over five seeds | Clean born-digital print. Arabic runs cut with the PDF's glyph boxes. 1,400 reference letters. | [`data/utrnet-test/`](data/utrnet-test/README.md) |
| Page pipeline (SegNet script labels, UTRNet for Arabic, Tesseract for English) on the 12 gold pages | **3.7%** (229 of 6,253 letters); English 6.6% | Development set: these pages guided the design. Seed 0, repeatable. Only one gold page is a dictionary page. | [`scripts/ocr_eval/`](scripts/ocr_eval/README.md) |
| One-shot vision models on the 12 gold pages, word error | Gemini 3.6 Flash 17.8%, Claude Sonnet 4.6 22.6% | One API call per page, fixed prompt. | [`data/gold/`](data/gold/README.md) |
| Short vowel marks from the PDF's own mark glyphs, 30 Kahawat-Kosh cards | Mark error 67% (UTRNet alone) to 8% (3 of 36) | 36 marks checked by the speaker. | `LOG.md`, 2026-11-11 |
| Line-by-line OCR sheet, Kahawat-Kosh page 50 | 0.9% character error, 17.5% word error | 20 gold lines; nearly all word errors are spaces. | `LOG.md`, 2026-10-24 |
| Word spacing: character n-gram space inserter, 100 locked Kahawat-Kosh cards | Space errors **116 to 52**; precision 90.9%, recall 95.0%; 45 of 79 scored cards exact (24 before) | Short Gojri idioms. Settings chosen by cross-validation on the other 100 cards; scored once. Prose check: of 67 added spaces on 55 Banjara and Dil-Darya cards, 32 right and 35 wrong. | `LOG.md`, 2026-11-23; `data/reviews/kahawat-spacing/test_log.tsv` |
| Language ID, Gojri or Urdu lines: character n-gram, group cross-validation | 78.4% accuracy, macro F1 76.5; Gojri precision 91%, recall 77% | Labels come free from the sources. Short idioms 51.1% right; lines of 61 or more letters 97.5%. The marker letters ݩ and ڵ alone: Gojri precision 100%, recall 12.6%. | `LOG.md`, 2026-11-23; `plans/RESEARCH-urdu-gojri-language-id-and-mixed-spacing.md` |
| OCR of random rows (Banjara, Dil-Darya) against the speaker's check | Letters **0.60%** (31 of 5,142), short vowel marks 5.6% (7 of 126); 173 of 1,314 spaces missing and 9 extra; 42 of 120 rows with no difference | 120 random rows from all pages of two born-digital books. These books were used in design work. Rows marked OK count the OCR text as truth. Run before the گ fix. | [`data/reviews/random-ocr-rows/`](data/reviews/random-ocr-rows/README.md) |
| Language ID on those books: the same tagger against the speaker's tags | 76.1% accuracy; Urdu precision 13.6% ("always Gojri": 88.6%) | 255 prose rows tagged Gojri or Urdu; 142 of the 262 tagged rows come from a few pages. | `LOG.md`, 2026-11-24 |
| Speech recognition: Whisper-small, fine-tuned | **22.7% word error**, 8.3% character error (no fine-tune: 73.8%, 33.2%); unseen speakers 21.6% | Common Voice Gujari, official test set (623 clips; no identical sentence in training; after normalisation 4 of 623 test clips (0.6%) have the same text as a training clip, 3 of them from speaker S6, who is not in training); 9,041 training clips from 3 speakers; Urdu language token; marks and punctuation removed before scoring; one run. | [`scripts/asr/`](scripts/asr/README.md) |
| Speech recognition: Whisper-medium, fine-tuned (same data and split) | **18.3% word error**, 6.9% character error (no fine-tune: 72.7%, 34.6%); unseen speakers 18.5% | Same test set and scorer; 2,500 steps; best dev checkpoint at step 1,750; one run. | [`scripts/asr/`](scripts/asr/README.md) |
| Speech recognition: Meta Omnilingual ASR LLM-7B, zero-shot (no training on our data) | **9.9% word error**, 3.15% character error; unseen speakers 9.6% (LLM-3B 12.2%, LLM-1B 13.4%, LLM-300M 14.9%) | Same 623 test clips and scorer; Gojri tag `gju_Arab`. Meta's paper lists Common Voice v22 as training data, which holds no Gujari (first in 23.0); its other sources are not ruled out. Read-aloud text only. | [`scripts/asr/`](scripts/asr/README.md) |
| Speech recognition: Meta Omnilingual ASR LLM-1B, fine-tuned on our split (same test set and scorer) | **12.5% word error**, 4.06% character error; unseen speakers 12.1% (the same model without training: 13.4%) | Meta's recipe, 400 steps, checkpoint chosen by dev error; training loss near zero while dev error stayed near 13%, so the model fits the training sentences. One run. | [`scripts/asr/`](scripts/asr/README.md) |
| Speech recognition on a new voice: the same Omnilingual models, no training on our data | Word error: LLM-7B **31.1%**, LLM-3B 29.2%, LLM-1B 28.3%; character error 12.7%, 11.9%, 12.1% | 1,229 clips that Common Voice 28.0 adds, one speaker. Nobody has checked that the text matches the audio, so part of the error can be wrong text. Do not read these numbers as model quality yet. | [`scripts/asr/`](scripts/asr/README.md) |
| UTRNet-Large, no training, against the InPage source text of one book (Tafsir, Para 3) | **3.25%** letter error with the small v ignored, 4.28% with it | 1,394 of 1,838 rows matched (90.9% of the letters); badly read rows drop out of the match. One book, seed 0. The book is not shared. | `LOG.md`, 2026-12-25 |
| UTRNet with two added output rows for ݩ and ڵ, test pages of the same book | Letter error 3.50% to **2.30%** | 8 test pages (296 rows) of the training book. Other books change little: random rows 1.09% to 1.15%, Kahawat-Kosh 1.51% to 1.59%, dictionary 2.1% unchanged. The gold-page check is open. | `LOG.md`, 2026-12-26 |

Statements that the data supports, and their limits:

- UTRNet-Large reads clean, short Nastaliq runs of this dictionary at about 2% letter error with no training. This is
  not comparable to scanned-page benchmarks.
- The page pipeline result (3.7%) is a development number. The locked test set (20 pages from 20
  books) is built, but the speaker's text for it is pending.
- One-shot vision models make about 18% word errors on these pages. That is too high for corpus text without review.
- The word-list splitter adds mostly right spaces: 86 of 101 on the 200 Kahawat-Kosh cards and 66 of 72 on the 66
  Banjara and Dil-Darya split checks, with spaces written by meaning. The two tests differ in book and truth, and the
  splitter still leaves 146 of the 232 missing spaces on Kahawat-Kosh, so word spacing stays open.
- The n-gram space inserter works on short Gojri idioms and does not carry over to prose or verse. The language tagger
  does not carry over to prose either.
- On random rows of Banjara and Dil-Darya (born-digital print), letters are in much better shape than word spaces.
- Re-running: only the gold bake-off can be re-run from this repository alone. The UTRNet 2.1% needs the dictionary
  PDF. The page pipeline needs the SegNet weights (on private S3) and the books. The ASR needs the Common Voice audio
  and an unpublished model. The spacing and language ID results need the local FLI corpus. Small derived files may
  be published later.
- On one new voice the speech models make two to three times their test-set error, and the 7B model is no longer the
  best. The cause is not known.
- All ASR scores use read-aloud Common Voice sentences from a pool of 3,852 book sentences. Each fine-tune is one run
  on three training speakers. Nothing is shown for free speech, and the scores are not comparable to other languages or
  test sets.

## What did not work

Each failure has a stored output and a reason in `LOG.md`.

| Method | Result |
|---|---|
| Claude Haiku 4.5, Qwen3-VL (vision models, Aug 2026) | Haiku: placeholder characters and wrong phrases; Qwen3-VL: swapped letters and words. |
| Decode table for the NOORIN fonts (Aug 2026) | 98.8% word error even with full key coverage. Abandoned. |
| Learning the NOORIN glyph clusters from text (Oct 2026) | 79% to 100% held-out word error. Closed. |
| Our own CRNN line model, trained on synthetic and real lines | 33.4% Arabic-letter error. Ruled out. |
| Qaari-0.1 (Urdu VLM) | 186% on line crops, 174% on the gold pages (runaway text). |
| Three TrOCR Urdu models from Hugging Face | 102% to 662%. |
| Kraken with its Urdu model | Behind UTRNet on the Kahawat cards. |
| Full fine-tune of UTRNet on our labels | Damages the letters. Only an output-layer fine-tune kept them. |

## Data

Published on Hugging Face (account [junaidaslam](https://huggingface.co/junaidaslam)):

| Dataset | Content |
|---|---|
| [gojri-english-dictionary](https://huggingface.co/datasets/junaidaslam/gojri-english-dictionary) | Text of the *Concise Gojri-English Dictionary* (Dr. M. R. Anjum Awan), CSV, JSONL and per-page TXT. CC BY-NC 4.0. |
| [gojri-devanagari-nastaliq-lexicon](https://huggingface.co/datasets/junaidaslam/gojri-devanagari-nastaliq-lexicon) | Gojri headwords in Devanagari and Nastaliq, with Roman and English glosses. |
| [gojri-nastaliq-ocr-gold](https://huggingface.co/datasets/junaidaslam/gojri-nastaliq-ocr-gold) | The 12-page OCR benchmark: page images, gold text, model outputs. |

This project does not share the full books. Get each book from its original source. Short excerpts (the 12 gold page images, the 20 locked test page images, the 200 dictionary line crops) and text
derived from the books (OCR text, dictionary text, lexicon) are shared under research terms, with a credit to the book.
The credits are in
[`data/pdf-corpus/CREDITS.tsv`](data/pdf-corpus/CREDITS.tsv).

Third-party data that the project uses but does not re-host: the FLI Gojri Literature Corpus (Mozilla Data
Collective) and Common Voice Gujari 26.0 and 28.0. See [`datasets/README.md`](datasets/README.md).

## Repository map

| Path | Content |
|---|---|
| [`docs/TIMELINE.md`](docs/TIMELINE.md) | Dated summary of the work, findings and decisions. |
| [`LOG.md`](LOG.md) | Full experiment journal, in date order. |
| [`ROADMAP.md`](ROADMAP.md) | Stages of the project and what comes next. |
| [`scripts/`](scripts/README.md) | All code, indexed by project stage in `scripts/README.md`. |
| [`data/manifest.csv`](data/manifest.csv) | Catalog of the 92 PDFs: hash, duplicates, encoding, scope, tier. |
| [`data/gold/`](data/gold/README.md) | OCR gold set and bake-off results. |
| [`data/test-locked/`](data/test-locked/README.md) | Locked test set: 20 pages from 20 books that no design step used. |
| [`data/reviews/`](data/reviews/README.md) | Every check the native speaker made against the print (the test truth). |
| [`data/ocr-output/`](data/ocr-output/README.md) | Machine OCR text of four full books, for Gojri speakers to review. |
| [`data/dictionary/`](data/dictionary/README.md) | The card of the published dictionary text. |
| [`data/utrnet-test/`](data/utrnet-test/README.md) | UTRNet test on the 200 dictionary lines: method, results, error list, examples. |
| [`data/decode/`](data/decode/README.md) | Font decode tables (Batool, Quran glyph ids) and the PDF mark glyph table. |
| [`data/lexicon/`](data/lexicon/README.md) | The Devanagari to Nastaliq lexicon. |
| [`data/pdf-corpus/`](data/pdf-corpus/README.md) | Credits and rights notice for the source books (the PDFs are private). |
| [`data/archive/`](data/archive/noorin-decode-spike/README.md) | Record of the abandoned NOORIN decode table. |
| [`plans/`](plans/) | Stage plans (historical) and research notes. |
| [`prompts/`](prompts/) | Versioned prompts for the vision-model and lexicon runs. |
| `CLAUDE.md`, `AGENTS.md` | Working briefs for the coding agents: current facts, rules and status. |
| [`CONTRIBUTING.md`](CONTRIBUTING.md), [`DATA-NOTICE.md`](DATA-NOTICE.md), [`LICENSE`](LICENSE) | How to help; rights for code and data; the code license. |

## Reproduce the scores

The two gold-page scorers need only Python 3 (standard library):

```
py -3 -X utf8 scripts/score_gold.py                       # word error of every model run on the 12 gold pages
py -3 -X utf8 scripts/ocr_eval/score_gold_letters.py      # Arabic-letter error of every run (add --latin for English)
```

The UTRNet test needs the UTRNet code and weights (non-commercial: CC BY-NC 4.0 in its LICENSE file, CC BY-NC-SA 4.0 in its README; not in this repository) and the dictionary PDF
(the *Concise Gojri-English Dictionary*; get it from its original source, see
[`data/pdf-corpus/CREDITS.tsv`](data/pdf-corpus/CREDITS.tsv)). The 200 line crops and the test truth are tracked in `data/reviews/dictionary-200-lines/`.
Steps: [`data/utrnet-test/README.md`](data/utrnet-test/README.md). Use `--seed` (default 0), because UTRNet keeps
its dropout on at inference; seed 0 gives 29 wrong letters of 1,400 (2.1%).

## Credits

- Dr. M. R. Anjum Awan: compiler of the *Concise Gojri-English Dictionary* (J&K Anjuman Taraqi Gojri Adab), the source of
  the dictionary text.
- Dr. Javaid Rahi: compiler and editor of many books in the collection (dictionaries, folklore, poetry).
- Prof. (Dr.) Rafique Anjum and Ms. Ruksana Sadiq: the Concise Gojri-English-Hindi Dictionary behind the lexicon.
- Forum for Language Initiatives (FLI): the Gojri Literature Corpus and Gojri orthography work.
- Mozilla Common Voice and the Gujari contributors.
- UTRNet: Abdur Rahman, Arjun Ghosh and Chetan Arora (ICDAR 2023).
- Meta's Omnilingual ASR and OpenAI's Whisper: the speech models (Apache 2.0 on their Hugging Face pages).

All book content stays under the copyright of its authors and publishers.

## License

Non-commercial use only. Code and prompts: PolyForm Noncommercial License 1.0.0 ([`LICENSE`](LICENSE)). Project data:
CC BY-NC 4.0, except where a folder has its own license file. Book content stays with its authors and publishers.
Details and third-party terms: [`DATA-NOTICE.md`](DATA-NOTICE.md).

## Contributions and contact

Corrections, native-speaker checks, more gold pages and rights-cleared Gojri text are welcome through issues or pull
requests. See [`CONTRIBUTING.md`](CONTRIBUTING.md).

- Review site: [gojriai.com](https://gojriai.com/)
- GitHub: [jaslam94/gojri-ai](https://github.com/jaslam94/gojri-ai)
- Hugging Face: [junaidaslam](https://huggingface.co/junaidaslam)
