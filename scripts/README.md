# Scripts index

Every script in this folder, grouped by the stage of the project it belongs to. Paths stay as they are, because
`LOG.md` and the dataset cards refer to them. Run all scripts from the repository root with `py -3 -X utf8 <script>`.

Status words: **current** (in use), **done** (its output exists; kept to show how it was made), **paused** (work
stopped, may resume), **ruled out** (the method failed; kept as evidence).

Third-party tools that some scripts need are not in this repository: the UTRNet code and weights (set `UTRNET_REPO`
and `UTRNET_WEIGHTS`), Tesseract 5, and for SageMaker runs the environment variable `SAGEMAKER_ROLE_ARN`. See
`DATA-NOTICE.md`.

## 1. Catalog of the PDF collection (Aug 2026, done)

| Script | What it does |
|---|---|
| `build_manifest.py` | Builds `data/manifest.csv`: one row per PDF with hash, duplicate group, category, encoding scheme, script, scope and tier. Read-only on the PDFs. |
| `inspect_pdf_glyphs.py` | Dumps the (font, codepoint) sequence of one PDF page. |
| `extract_clean_text.py` | Extracts text from the PDFs that already hold correct Unicode (the Devanagari dictionary). |
| `build_pdf_credits.py` | Builds `data/pdf-corpus/CREDITS.tsv` from the manifest. |
| `corpus/build_blog_lang_review.py` | Review page (129 chunks, draft tag hidden) for the speaker to tag Gojri, Urdu, same in both, mixed or unsure. With `--site DIR`, writes the review site page for slug `blog-language`. |
| `corpus/score_blog_lang_review.py` | Scores the blog filter against the speaker's marks: precision of the kept text, Gojri words lost. |
| `corpus/filter_gojri_blog.py` | Keeps the Gojri parts of the fetched blog posts: tags chunks of 80 or more letters with the language tagger (`gju`, `urd`, `unsure`). A draft for the speaker's check. |
| `corpus/fetch_blogger.py` | Fetches the posts of a public Blogger blog through its feed (2 s between requests) into `datasets/gojri-blogs/`. |
| `split_spread.py` | Splits a two-page-spread page image at its centre into the right and the left page. |

## 2. OCR gold set and the vision-model bake-off (Aug 2026, done)

| Script | What it does |
|---|---|
| `build_gold_candidates.py` | Renders the gold-set candidate pages. |
| `build_test_gold_page.py` | **Current.** Correction page for the locked test set (draft beside page image); `apply` writes the gold files. With `--site DIR`, writes the review site page for slug `test-pages`. |
| `build_locked_test.py` | **Current.** Drew and froze the locked test set in `data/test-locked/` (20 pages from 20 unseen books). Run once only; it refuses to redraw. |
| `crop_gold_images.py` | Crops gold page images to their content box. |
| `ocr_test_common.py` | Shared prompt, file naming and run log for the model tests. |
| `gemini_ocr_test.py`, `bedrock_ocr_test.py` | Transcribe a gold page with Gemini 3.6 Flash, or with a model on AWS Bedrock (Claude Haiku 4.5, Claude Sonnet 4.6, Qwen3-VL, Kimi K2.5, Llama 4 Maverick, Pixtral Large). |
| `score_gold.py` | **Current.** Word error of every `*_original.txt` run against `<page>_gold.txt`. Standard library only. |
| `update_bakeoff_csv.py` | **Current.** Rewrites `data/gold/bakeoff_results.csv` from `score_gold.py`. Run after any gold edit. |

## 3. Font decode tables (Aug to Oct 2026)

| Script | What it does |
|---|---|
| `census_batool.py`, `dump_batool_lines.py`, `crop_unknown_batool.py`, `decode_batool.py` | Batool font table for `Gojri-English-Dictionary.pdf` (done): count codes, dump lines, crop unknown codes, decode pages. Table: `data/decode/batool_pua_seed.json`. |
| `score_batool_gold.py` | Scores the Batool decode of page 25 against the `dict_alif` gold page. |
| `batool_pass2_gemini.py`, `batool_pass2_audit.py` | Pass 2 (Gemini with the page image) and the image-against-text audit for all 474 body pages (done). |
| `build_dictionary_release.py` | **Current.** Builds the Hugging Face release of the dictionary text (`data/release/`, gitignored). |
| `census_quran.py`, `dump_quran_gids.py`, `crop_quran_gids.py`, `decode_quran.py` | Quran glyph-id table (paused). Table: `data/decode/quran_gid_seed.json`. |

The NOORIN decode-table scripts were removed when that path failed (Aug 2026). See
`data/archive/noorin-decode-spike/README.md`.

## 4. Devanagari to Nastaliq lexicon (Sep to Nov 2026, done)

| Script | What it does |
|---|---|
| `dict_translit_common.py` | Shared helpers. |
| `dict_translit_pass1.py` | Pass 1: Devanagari headwords to a Nastaliq draft with Aksharamukha rules. |
| `dict_translit_pass2.py` | Pass 2: refines the draft with Gemini. |
| `dict_translit_verify_batch.py` | Builds a batch of rows for the speaker to check. |
| `lexicon_initial_heh.py` | Writes ھ at the start of Gojri words (the speaker's rule of Nov 2026). |

## 5. Speaker review tools

| Script | What it does |
|---|---|
| `review/build_review.py`, `review/review_template.html`, `review/summarize_review.py` | The dictionary review page (200 lines and 160 font codes) and its summary. See `review/README.md`. Results: `data/reviews/dictionary-200-lines/`. |
| `fli_review.py` | Sample review page for the FLI literature corpus, and its text defect rate. |

## 6. Synthetic data and our own line model (Nov 2026, ruled out)

All in `synth/`. Our CRNN reads the Arabic-script letters of the 200 reviewed lines at 33.4% error, so it is not
used. The label tools are still current.

| Script | What it does |
|---|---|
| `synth/synth_generate.py`, `synth/synth_aug.py`, `synth/synth_preview.py` | Render Gojri text into Nastaliq line images, add scan damage, preview a sample. |
| `synth/mine_batool_pairs.py` | Cuts real-print line crops from the dictionary PDF and pairs them with labels. |
| `synth/merge_decode_letters.py`, `synth/make_clean_labels.py` | **Current.** Rebuild the real-print labels from the corrected font table, and write the training label files. |
| `synth/ocr_train.py`, `synth/sagemaker_launch.py`, `synth/sm_entry.py` | CRNN-CTC trainer and its SageMaker launch (ruled out). |
| `synth/build_utrnet_runs.py` | Cuts the Arabic-script runs out of the dictionary lines for the UTRNet fine-tune. |

## 7. OCR model search and the page pipeline (Nov 2026, current)

In `ocr_eval/`. Full results: `ocr_eval/README.md`.

| Script | What it does |
|---|---|
| `utrnet_arabic_eval.py` | **Current.** UTRNet-Large, zero-shot, on the Arabic runs of the 200 reviewed lines (2.1%; use `--seed`). |
| `utrnet_latin_eval.py` | UTRNet on the English parts of the same lines (it cannot read them). |
| `ocr_eval/ocrlib.py` | Shared reader code: UTRNet, Tesseract, row and run helpers. |
| `ocr_eval/ocr_page.py` | **Current.** The page pipeline: rows, SegNet script runs, UTRNet for Arabic, Tesseract for English. |
| `ocr_eval/score_gold_letters.py` | **Current.** Arabic-letter error of every run on the 12 gold pages. Standard library only. |
| `ocr_eval/utrnet_gold.py` | UTRNet alone on the gold pages with a simple line splitter. |
| `ocr_eval/build_segmenter_data.py`, `ocr_eval/sm_seg/`, `ocr_eval/launch_segnet.py` | Build per-column script labels and train SegNet on SageMaker. |
| `ocr_eval/dump_script_chunks.py`, `ocr_eval/eval_script_tesseract.py`, `ocr_eval/eval_line_reader.py` | Script detection tests and the mixed-script line reader test. |
| `ocr_eval/dump_arabic_runs.py`, `ocr_eval/score_qaari.py`, `ocr_eval/sm_qaari/`, `ocr_eval/launch_qaari*.py`, `ocr_eval/sm_trocr/`, `ocr_eval/launch_trocr.py` | Qaari and three TrOCR Urdu models on the same crops and pages (ruled out). |
| `ocr_eval/kraken_compare.py` | Kraken with its Urdu model against UTRNet on the Kahawat cards (behind UTRNet). |
| `ocr_eval/finetune_utrnet.py`, `ocr_eval/launch_finetune.py`, `ocr_eval/sm_finetune_entry.py`, `ocr_eval/launch_sweep.py`, `ocr_eval/sm_sweep_entry.py` | UTRNet fine-tune for short vowel marks (only the output layer helped; replaced by the PDF mark method). |
| `ocr_eval/restore_marks.py` | Restores marks from a marked word list (small gain; not used). |

## 8. Book OCR, PDF marks and word spacing (Nov 2026, current)

| Script | What it does |
|---|---|
| `ocr_eval/ocr_kahawat.py`, `ocr_eval/launch_ocr_pdf.py`, `ocr_eval/sm_ocr_entry.py`, `ocr_eval/english_spans.py` | Kahawat-Kosh (two columns) OCR, with Tesseract for its English notes. |
| `ocr_eval/export_ocr_output.py` | **Current.** Copies the machine OCR text of the full-book runs to `data/ocr-output/` for review. |
| `ocr_eval/ocr_prose_pages.py`, `ocr_eval/launch_prose_pages.py`, `ocr_eval/sm_prose_entry.py` | Single-column prose and poetry OCR; `--pdf-marks` adds the PDF's own mark glyphs. |
| `ocr_eval/pdf_marks/` | Short vowel marks, takhallus and the small "v" taken from the PDF text layer by glyph outline hash. See `ocr_eval/pdf_marks/README.md`. Table: `data/decode/noori_marks_seed.json`. |
| `ocr_eval/build_kahawat_review.py`, `ocr_eval/score_marks.py` | Kahawat review cards for the speaker, and the mark score against them. |
| `ocr_eval/build_prose_review.py`, `ocr_eval/score_prose_review.py` | Prose review cards, and letter, mark and space error against them. |
| `ocr_eval/build_spacing_review.py`, `ocr_eval/space_fix.py`, `ocr_eval/space_review.py` | Word spacing: a review page, a word-list splitter, and an accept/reject page for its proposals. |
| `ocr_eval/score_splits.py` | Scores the splitter against the 66 speaker-checked split cards (`data/reviews/prose-word-splits/`). |
| `ocr_eval/score_spacing.py` | Letter, mark and space error of the Kahawat-Kosh OCR text against the 200-card spacing review (`data/reviews/kahawat-spacing/`); `--fix 4` also scores the splitter. |
| `ocr_eval/spacing_lm.py`, `ocr_eval/spacing_experiment.py` | Character n-gram space inserter, and its split, cross-validation and locked test on the Kahawat cards. |
| `ocr_eval/score_prose_spacing.py`, `ocr_eval/space_review_model.py`, `ocr_eval/score_space_rule_random.py` | The inserter on the prose reviews, the card page for its proposals, and its score on the random rows. |
| `ocr_eval/langid.py`, `ocr_eval/build_lang_tag_review.py`, `ocr_eval/build_lang_context_review.py` | Gojri-or-Urdu line tagger, and the speaker's tagging pages. |
| `ocr_eval/beam_ctc.py`, `ocr_eval/beam_experiment.py` | CTC prefix beam search for UTRNet with a character n-gram model, and its test against greedy reading on speaker-checked rows. Result: no gain (LOG.md, 2026-12-21). |
| `ocr_eval/build_random_ocr_review.py` | Check page for 120 random OCR rows (`data/reviews/random-ocr-rows/`). |
| `ocr_eval/build_random_ocr_review_batch2.py` | Check page for 120 random Gojri rows of two new books (run `prose-batch2`). With `--site DIR`, writes the review site page for slug `ocr-rows`. |
| `ocr_eval/build_dictionary_spacing_review.py` | Check page for the word spaces of the 200 dictionary lines (waits for the speaker). With `--site DIR`, writes the review site page for slug `dictionary-spaces`. |
| `ocr_eval/pdf_marks/word_glyphs.py`, `ocr_eval/pdf_marks/gaf_fix.py` | Shadda from the whole-word glyphs; گ read for ک under a pesh, fixed with the PDF glyph. |
| `ocr_eval/launch_marks.py`, `ocr_eval/sm_marks_entry.py` | The Kahawat-Kosh mark step as a SageMaker job. |
| `ocr_eval/build_allah_review.py`, `ocr_eval/apply_allah_fixes.py` | Check page for the flagged اللّٰہ fields, and the step that writes the speaker's fixes into the run. |
| `ocr_eval/kahawat_release.py`, `ocr_eval/build_release_outliers.py` | Kahawat-Kosh release table with added idiom spaces, and the check page for fields that look wrong. |
| `ocr_eval/apply_allah_fixes.py`, `ocr_eval/apply_outlier_fixes.py`, `ocr_eval/apply_spacing_review.py`, `ocr_eval/build_known_errors.py` | Put the speaker's fixes (and the PDF's English text, and the 200 retyped idioms of the spacing review) into the Kahawat-Kosh run before the release; the last script makes the page for 10 known errors. The card is `data/kahawat-kosh/`. For `build_known_errors.py`, `--site DIR` writes the review site page for slug `kahawat-errors`. |
| `ocr_eval/inpage/inp_decode.py`, `ocr_eval/inpage/layout_split.py`, `ocr_eval/inpage/score_inp.py` | InPage `.inp` to Unicode (the code table is read from a local copy of KamalAbdali/InpageToUnicode's `InpToUni.c`, not in the repo), single-column blocks of a PDF page, and UTRNet scored against the InPage text (Para 3 test, 2026-12-25). |
| `ocr_eval/inpage/build_labels.py`, `ocr_eval/inpage/cache_features.py`, `ocr_eval/inpage/train_head.py`, `ocr_eval/inpage/make_weights.py` | UTRNet output layer trained on the Para 3 pairs, with ڵ and ݩ as new letters: labels, saved features, training, weight file. Plan: `plans/PLAN-utrnet-gojri-letters-finetune-20261226.md`. |
| `ocr_eval/inpage/other_rows.py`, `ocr_eval/inpage/launch_cache.py`, `ocr_eval/inpage/sm_cache_entry.py`, `ocr_eval/inpage/check_other_books.py` | Training rows from other books, the feature cache as a SageMaker job, and the no-harm checks on the random rows and the Kahawat cards. |
| `ocr_eval/build_gold_v_review.py` | Check page for the small v (ڵ, ݩ) on the gold pages (waits for the speaker). With `--site DIR`, writes the review site page for slug `small-v`. |
| `swap_noon_v.py` | **Current.** Swaps noon with small tah U+0768 to noon with small v U+0769 in the listed project data paths. Dry run by default; `--apply` writes and verifies 0 U+0768 left. |

## 9. Speech recognition (Nov 2026, current)

In `asr/`. Results and details: `asr/README.md`.

| Script | What it does |
|---|---|
| `asr/prepare_cv_split.py` | Common Voice Gujari split (sentence-disjoint from the official test set) and private S3 staging. |
| `asr/launch_whisper.py`, `asr/sm_whisper/` | Whisper fine-tune (small, medium; LoRA option for large-v3) and scoring as one SageMaker job. |
| `asr/launch_omni.py`, `asr/sm_omni/` | Meta Omnilingual ASR with no training, scored on the test set. |
| `asr/omni_ft/make_parquet.py`, `asr/launch_omni_ft.py`, `asr/sm_omni_ft/` | Data conversion and fine-tune of Omnilingual ASR. |
| `asr/voice_test.py`, `asr/sm_voice/` | **Current.** Own-voice test: sheet, SageMaker job, download, score. |
| `asr/perf_check/` | Local check of Whisper-small (`docs/asr_performance_check.md`): scoring, error analysis, label review page, demo. |
| `asr/transcribe.py` | Runs the trained Whisper model on your own audio (CPU). |

`ocr_eval/requirements.txt` lists the packages for the SageMaker jobs (PyMuPDF, Pillow, NumPy, SciPy).

## 10. Review site (Dec 2026, current)

In `review_site/`. The local site is `local/review-site/` (gitignored). Build it with
`py -3 -X utf8 scripts/review_site/build_site.py`. The public site is
https://gojriai.com/ (GitHub Pages, branch `gh-pages`).

| Script | What it does |
|---|---|
| `review_site/shell.py` | Shared page layout, CSS, header, help box, name box, toolbar, bottom bar, send box, picture wrapper, zoom, and common page JavaScript. |
| `review_site/build_site.py` | Writes `review_site/check_cards.json`, builds `local/review-site/` from the six `--site` builders, writes the start page, copies the font, and runs section 7 checks and F1 to F18 checks. |
| `review_site/browser_check.py` | Headless browser checks: export equality without check cards against old local pages, check card export and intake split, 2 MB load refusal, load-file round trip, help-box state, tab, zoom, filename rules, task 5 layout, console errors, screenshots, and no sideways scroll at 320 to 1280 px with real scroll bars (F18). |
| `review_site/config.py` | Shared task list: slugs, storage keys, totals, titles, builder paths and download names metadata. |
| `review_site/assets.py` | Writes site pictures as PNG, or lossless WebP when at least 30% smaller and pixel-equal. |
| `review_site/credits.py` | One loader and renderer for `data/pdf-corpus/TITLE-PAGES.tsv`; fails the build when a site book has no row. |
| `review_site/task_specs.py` | Card ids and mark values for intake and agree, taken from each builder and its own data. |
| `review_site/check_cards.py` | Selects hidden check cards from speaker labels with seed 20261228, writes `review_site/check_cards.json`, and places them in the site pages. |
| `review_site/intake.py` | Checks one helper review file with the 2 MB and text limits, splits task cards to `data/reviews/contrib/<slug>/<name>_<YYYYMMDD>.json`, scores check cards to `<name>_<YYYYMMDD>.check.json`, prints the trust result, and lists cards whose helper text holds Arabic ه (rule 7; text not changed). |
| `review_site/test_intake.py` | Tests intake: trusted and not-trusted files, 2 MB plus one byte, 5,001 characters, control character, too many entries, the Arabic ه list, and old refusals. |
| `review_site/agree.py` | Compares two helper files of one task; imports `ocrlib.FOLD`, and reports differing marks and text letters, marks and spaces apart. |
| `review_site/publish_site.py` | Builds and checks the site for `--dry-run` (default); runs `--push`, `--remove <slug>` and `--takedown-all [--squash]` through a `gh-pages` git worktree under `local/tmp/`; writes `.nojekyll` and the `CNAME` file that holds the domain `gojriai.com`; never touches `main`. |
