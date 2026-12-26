# Plan: UTRNet fine-tune on the Para 3 InPage pairs (2026-12-26)

Status (2026-12-26): done, see Outcome at the end. The speaker chose option B with A as control, confirmed ڵ and ݨ in
the print of Para 3 (page 2: `ایکݨ`, `ناڵ`), and let Claude check the 30 labels.

## Why
- The Para 3 test (`local/inpage-test/README.md`) gives the first full-text Gojri score: letter error 3.25% with the small v
  folded, 4.28% with it (rows with at most 35% error, 84,862 truth letters, seed 0).
- The main errors are Gojri letters: ڵ read as ن (275 of 2,761 edits), extra ن and ا around ڵ and ݨ (305), ں read as ن (105).
- UTRNet cannot write ڵ or ݨ: `UrduGlyphs.txt` (its character list) has neither (checked). It has ں.
- The pair gives true labels on NOORIN print: 1,394 matched rows on 32 pages, 9 to 50 rows a page, with the typist's
  marks (zer 294, pesh 399, zabar 220 in the whole text). Up to now, true NOORIN labels were a few hundred hand-made rows.

## Lessons from the fine-tune of 2026-11-10 (LOG.md)
- Training all weights damages the letters (collapse at lr 2e-5 to 3e-5, slow loss at 5e-6). Do not train all weights.
- Training only the output layer (46,774 of 47.3 million weights, lr 2e-4, 250 to 750 steps) is safe for the letters and
  improved marks on the dictionary. The gain did not carry over to Kahawat (Batool print against NOORIN print).
  This time the training print is NOORIN, the same family as Kahawat-Kosh and about 30 other books.

## Method
1. **Labels.** For each matched row, the label is its truth segment from `score_inp.py`, with marks and spaces put back
   from the InPage text (the alignment is on letters only). Truth fixes as in the test. The ﷺ sign is a picture-like
   ligature that UTRNet does not have: rows with ﷺ stay out of training and test (55 rows).
2. **New output classes (option B, recommended).** Add ڵ and ݨ to the character list, and two rows to the output layer,
   started from the rows of ل and ن. The model then writes the Gojri letters itself, also on scans that have no PDF marks
   (the 1,153 image-only pages). Option A keeps the character list and trains with folded labels (ڵ=ل, ݨ=ن); the small v
   then still comes from the PDF marks, which only NOORIN PDFs have. Run A as the control arm.
3. **Cached features.** Only the output layer trains, so the rest of the model gives the same numbers every time
   (`ocrlib` resets the seed before each read). Read every row once, save the features before the output layer, and
   train the layer on the saved features. A row wider than 11 line heights is read in chunks (741 of 1,394 rows): the
   features of its chunks are joined right to left and the CTC loss uses the whole label, so no label split is needed.
   Training then runs on the CPU in minutes; the one read of about 1,400 rows takes about 40 minutes with three processes.
   No SageMaker cost, unless a later arm trains more than the output layer.
4. **Split by page, fixed before any training.** Test: 8 pages (every fourth page, odd and even layouts). Validation:
   4 pages. Training: the other 20 pages. The test pages are scored once per final setting.
5. **Settings.** lr 2e-4, 250 to 750 steps, batch 12 (the safe values from November); validation picks the step.
   One seed for the split; report the reader with seed 0 as before.

## Tests (all before and after, same scorer)
| Test | What it shows | Size |
|---|---|---|
| Para 3 test pages | gain on this book | about 350 rows |
| Kahawat-Kosh, 200 spacing cards (speaker text) | NOORIN, other book, Gojri idioms | 200 cards |
| Random prose rows, Banjara and Dil-Darya (speaker check) | other NOORIN books, mostly Urdu | 120 rows |
| Dictionary, 200 reviewed lines (Arabic runs) | Batool print: no-harm check | 200 lines |
| 12 gold pages (`score_gold_letters.py`) | page pipeline: no-harm check | 6,253 letters |

Scores: letter error with and without the v, ڵ and ݨ precision and recall, mark error, and space error (Para 3 only, and
only as a side figure: the typist's spaces are not all visible in the print).

## Success rule (fixed now)
- Para 3 test pages: letter error with the v falls by at least a third (for example 4.3% to 2.9% or lower), and ڵ is read
  right in at least 80% of cases.
- Kahawat cards: letter error falls, or rises by no more than 0.1 points.
- Dictionary 200 lines, random 120 rows and gold pages: letter error rises by no more than 0.1 points.
If the rule fails, the plain model stays, and the result goes into LOG.md as a negative result.

## Risks
- One book and one typist: the model can learn this book only. The Kahawat and random-row tests check this.
- Label noise at row ends (the alignment has free ends). A check of 30 random training labels against the crop images
  comes before training (speaker page or a Claude read at narrow zoom, see the narrow-crop rule).
- Spelling of this book (Poonch forms such as `غو`, `غا`) comes into the output layer's habits. The output layer only maps
  features to letters, so the risk is small, but the Kahawat test checks it.
- Rights: UTRNet is CC BY-NC (LICENSE) or CC BY-NC-SA (README); the Para 3 files show no license. The weights and the
  training data stay private and local. Nothing is published.

## Steps and cost
1. Label builder and page split (local). 2. Feature cache (local, about 40 minutes). 3. Arms A and B, a few lr and step
values (local, minutes each). 4. Tests above (local; the Kahawat and random-row tests reuse their crops). 5. LOG.md entry.
Cost: no AWS cost expected. Speaker time: the 30-label check, if the speaker does it.

## Decisions for the speaker
1. Option B (new ڵ and ݨ classes) with A as control, or A only?
2. Who checks the 30 training labels: the speaker (a short HTML page) or Claude?
3. Does the speaker confirm that the print of this book shows ڵ where the InPage text has `لػ`, and ݨ for `نػ`?

## Outcome (2026-12-26)
Code: `scripts/ocr_eval/inpage/`. Full numbers: `LOG.md` (2026-12-26) and the local log `local/inpage-test/README.md`.
- Labels: 1,279 rows (train 824, val 159, test 296). Claude checked 30 random training labels against the crops: 4 fixes
  in the builder (edge punctuation, first letter), 1 row with a heading dropped; then 29 of 29 right.
- A and B (all output rows learn): B reached 1.53% on the test pages (from 3.50%), but failed the no-harm checks
  (random rows 1.09% to 2.08%, dictionary 2.1% to 3.1%, gold 3.7% to 4.0%): Latin digits forgotten, more گ read as ک.
- Bmin (only the two new rows learn): test 2.30%; failed Kahawat (1.51% to 1.69%) and gold: the new rows fired on other
  print without a v.
- BminN (Bmin plus 1,105 rows of six other books without a v; one GPU job for the features, about $0.16): test 2.30%,
  ڵ 97 of 109 right; random rows +0.06, Kahawat +0.075, dictionary unchanged: pass. Gold 3.7% to 4.1% with the v counted:
  fail as written. The gold texts have no ڵ or ݨ except Gojri-Ghazal, and the print of the Adbiyaat and Kulyate pages
  shows the v on words where the model writes it. With the v folded on both sides the gold score is 3.6% to 3.5%.
- Changes to this plan on the way: other-book rows (not in the plan) were added after Bmin failed; the test pages were
  looked at three times (B, Bmin, BminN), so the Para 3 test figure is no longer a clean first look.
- Open: the speaker checks the 44 v words on the gold pages (`build_gold_v_review.py`); then the gold texts get the
  speaker's v and both models are scored again. Until then the plain model stays in use.
