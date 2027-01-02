# Plan: public review site on GitHub Pages (2026-12-27)

Status: plan written by Claude, 2026-12-27. Implementation by OpenCode. Claude reviews each phase. Phases 1 to 4,
phase 5 (publish) and the phase 6 docs are done: the site went live on 2026-12-28. The book-style redesign went live
the same day, and a second design (green band, white cards) replaced it. Phase 7 (check cards and size limit,
section 10) is done and live (commit `7c87638`). Known limit: check cards come from other books (see `LOG.md`).
2026-12-29: sideways scroll fixed (commit `72ac20a`); check F18 tests every page at 320 to 1280 px with real scroll bars.
2027-01-02: the site moved to https://gojriai.com/. The old address `https://jaslam94.github.io/gojri-ai/` redirects there.
`publish_site.py` writes the `CNAME` file on every publish. See `LOG.md`.
Steps that publish (push to GitHub, turn on Pages) wait for the user's "yes" at the time of the step.

## 1. Goal

Put the open review pages on a public web site, so that Gojri speakers who want to help can check and correct data.
They must not need any technical skill. The site lists the tasks. Each task page works on a phone and on a computer,
saves work in the browser, and gives a file that the helper sends back.

The site is for labelling only. A task page comes off the site when its review is done. The site does not offer the
books or the datasets for download.

## 2. User decisions already made (2026-12-27)

1. Publish every page that waits for a review, with clear credits to each source.
2. Do not publish a page whose source has strict terms against re-hosting.
3. The interface must be easy for a non-technical person.
4. A page comes off the site when its review is done.
5. OpenCode implements, Claude plans and reviews.

## 3. Pages: in or out

| # | Task (site name) | Current local page | Builder script | Cards | Export file today | Source | Site |
|---|---|---|---|---|---|---|---|
| 1 | Small v in the gold pages | `local/gold-v-review/gold_v_review.html` | `scripts/ocr_eval/build_gold_v_review.py` | 44 | `gold_v_marks.json` | 12 gold pages (see `data/gold/candidates.csv`) | **In** |
| 2 | Check OCR rows of two new books | `data/ocr/prose-batch2/random_ocr_review.html` | `scripts/ocr_eval/build_random_ocr_review_batch2.py` | 120 | `review_marks_batch2.json` | Gojri-Afsana, Zanbeel (Gojri pages only) | **In** |
| 3 | Kahawat-Kosh known errors | `data/ocr/kahawat-final3/known_errors.html` | `scripts/ocr_eval/build_known_errors.py` | 10 | `review_marks.json` | Kahawat-Kosh | **In** |
| 4 | Word spaces in dictionary lines | `data/ocr/dict-spacing/spacing_review.html` | `scripts/ocr_eval/build_dictionary_spacing_review.py` | 195 | `review_marks.json` | Concise Gojri-English Dictionary (Dr. M. R. Anjum Awan) | **In** |
| 5 | Write the text of 20 test pages | `data/test-locked/review.html` | `scripts/build_test_gold_page.py build` | 20 | `test_gold.json` | 20 books in `data/test-locked/pages.tsv` | **In** |
| 6 | Gojri or Urdu? (blog text) | `datasets/gojri-blogs/review/review.html` | `scripts/corpus/build_blog_lang_review.py` | 129 | `blog_lang_tags.json` | Blogs Gojri Zuban o Adab, Rang-e-Watan | **In** |
| 7 | FLI corpus text check | `data/fli-review/review.html` | `scripts/fli_review.py build` | 103 | `fli_review_marks.json` | FLI Gojri Literature Corpus (Mozilla Data Collective, CC BY-NC 4.0) | **Wait for the user** (see 3.1) |
| 8 | 50 Common Voice 28.0 clips | `local/voice-test-cv28/review/review.html` | `scripts/asr/perf_check/build_clip_review.py` | 50 | | Common Voice audio | **Out**: Common Voice terms forbid re-hosting the clips |
| 9 | Whisper error labels | `local/asr-check/label_review/review.html` | `scripts/asr/perf_check/build_label_review.py` | 50 | | Common Voice audio | **Out**: same reason |

### 3.1 Open question for the user: FLI corpus (page 7)

The license is CC BY-NC 4.0, which allows sharing with credit for non-commercial use. But `datasets/README.md` says
the project does not re-publish this corpus ("third-party corpus terms"). Claude did not check the Mozilla Data
Collective terms of use for this dataset. Before page 7 goes on the site, the user decides, or Claude reads the Data
Collective terms and reports. Default: page 7 stays off the site.

### 3.2 Pages 8 and 9 (audio)

Out of the site. The speaker does them locally as before. A helper who wants to check audio can use the Common Voice
"Listen" task for Gujari on commonvoice.mozilla.org. In release 28.0, 1,222 new clips had no votes; votes there help
Common Voice directly (Claude did not check the current vote count on the site). The site start page may say this in one line with a link. This is optional.

### 3.3 Pages that are done (not on the site)

Every page whose marks are already in `data/reviews/` is done: dictionary 200 lines, Kahawat first 30, second 30,
spacing, اللہ fields, outliers, prose pages, language tags, model spaces, word splits, random rows. The older run
folders (`data/ocr/kahawat-gpu*`, `kahawat-pdfmarks*`, `data/ocr/prose-words/*`, `data/review/`) are old copies.
None of these go on the site.

## 4. Design

### 4.1 One shell, the old card logic

The seven builders already write pages with the same idea: a card per item, a picture, a text box, buttons, marks in
`localStorage`, a download button. Do not write seven new pages. Do this:

- New module `scripts/review_site/shell.py`. It holds the common page parts: CSS, header, help box, name box,
  progress bar, bottom bar with the save and send buttons, credits footer, the "taken down after review" notice.
- Each builder in the table (pages 1 to 6, and 7 if the user says yes) gets a new option `--site <dir>`. Without
  the option the builder writes the local page exactly as today (no change to its output; check with a byte diff).
  With the option it writes `<dir>/<task-slug>/index.html` and the pictures, and uses the shell.
- The card logic of each page (what the buttons store) stays as it is, so the exported marks keep the same structure,
  and the scripts that read them (`build_test_gold_page.py apply`, `score_blog_lang_review.py`, `fli_review.py score`,
  and later scorers) work with no change.
- New script `scripts/review_site/build_site.py`: runs every builder with `--site local/review-site`, writes the start
  page `local/review-site/index.html`, copies the font, and runs the checks of section 7. Output folder
  `local/review-site/` (gitignored, inside the repository, as the project rule says).

### 4.2 Task slugs and storage keys

| Task | Slug | localStorage key (keep the old one) | Download name on the site |
|---|---|---|---|
| 1 | `small-v` | `gold_v_review_20261226` | `small-v_<name>_<YYYYMMDD>.json` |
| 2 | `ocr-rows` | `random_ocr_batch2_20261221_120` | `ocr-rows_<name>_<YYYYMMDD>.json` |
| 3 | `kahawat-errors` | `kahawat_known_errors_v1` | `kahawat-errors_<name>_<YYYYMMDD>.json` |
| 4 | `dictionary-spaces` | `dict_spacing_v1` | `dictionary-spaces_<name>_<YYYYMMDD>.json` |
| 5 | `test-pages` | `test_gold_v1` | `test-pages_<name>_<YYYYMMDD>.json` |
| 6 | `blog-language` | `blog_lang_25751dbe` | `blog-language_<name>_<YYYYMMDD>.json` |
| 7 | `fli-text` | `fli_review_c6b5d5e5` | `fli-text_<name>_<YYYYMMDD>.json` |

- On the site, prefix every key with `gojri_review:` (all pages share one origin, `jaslam94.github.io` at the time, `gojriai.com` since 2027-01-02). The prefix
  keeps them apart from other sites on the same origin.
- The helper's name is kept once under `gojri_review:name` and used by every task.
- `<name>` in the file name: the name with every character outside `A-Za-z0-9-` changed to `-`, at most 30
  characters, `helper` when empty.
- The JSON content stays the old structure. Do not add keys to it: some readers loop over every key as a card id.
  The reviewer's name is in the file name and in the GitHub issue.

### 4.3 What the helper sees

Start page (`index.html`):
- Title "Help Gojri AI: check Gojri text" and the same in Urdu.
- Three steps in big type, with a number in a circle:
  1. Pick a task.
  2. Look at the picture and fix the text. Your work saves in this browser by itself.
  3. When you stop, press **Save my work**, then send the file.
- One card per task: title (English and Urdu), one line on what to do, number of items, a time estimate (about 30
  seconds a card for tasks 1, 2, 3, 6; about 1 minute for task 4; about 10 to 20 minutes a page for task 5), and a
  progress line read from `localStorage` ("12 of 44 done on this device").
- Rules box (open on first visit, then a link): the spelling rules of section 4.5.
- Footer: project link, the accuracy and AI-use notice (the same text as the README "About this project"), the credits
  link, the takedown line.

Task page:
- Top: task title, one short paragraph of what to do, a "How to do this task" box with one worked example (picture
  plus the right answer). Example cards come from cards the speaker already reviewed in `data/reviews/` for the same
  kind of task (for example a Kahawat spacing card for task 4), never from the cards of the task itself.
- Name box at the top if no name is saved yet: "Your name or a nickname (shown with the work you send)". Not
  required; empty gives `helper`.
- Cards: big picture (full width, `loading="lazy"`), the text box (right-to-left, Nastaliq font, at least 22 px on a
  phone), and the buttons of the old page with plain labels:
  - OK/Wrong/Unsure pages: **Correct as shown**, **I fixed it**, **Not sure**. "I fixed it" is chosen by itself when the
    helper changes the text. A "Reset text" link puts the first text back.
  - Small v page: **Yes, add the v**, **No v here**, **Not sure**.
  - Test pages: **Done with this page**, and the text box is tall.
  - Blog page: **Gojri**, **Urdu**, **Same in both**, **Mixed**, **Not sure** (the labels of the old page, keep its values).
- A card that is done turns green with a check mark. "Show only cards not done" filter.
- Bottom bar, fixed: progress ("23 of 120 done"), **Save my work** (downloads the file), **How to send**.
- "How to send" box:
  1. Press **Save my work**. The file goes to your Downloads folder (on a phone: Files app, Downloads).
  2. Send it in one of two ways:
     - **Open the send form** (GitHub issue form, link to section 4.6; needs a free GitHub account), or
     - send the file to the person who gave you this link (WhatsApp or email).
  3. You can come back later and go on. Your work stays in this browser on this device. Do not clear the browser data
     before you send the file.
- A warning when the helper leaves the page with marks not saved since the last change ("You have work that is not
  saved to a file").

Language of the interface: English, with an Urdu line under each title and under each of the three steps. Claude
drafts the Urdu text; the user checks it before the site is published (phase 5). No Gojri interface text unless the
user writes it.

Look: plain, high contrast, big touch targets (at least 44 px), no frames, works without JavaScript errors in Chrome,
Edge, Safari on iPhone, Chrome on Android. No tracking, no analytics, no cookies, no outside requests.

Font: `Noto Nastaliq Urdu` (SIL Open Font License 1.1), served from the site (`fonts/`), with its license file next to
it. No Google Fonts request.

### 4.4 Pictures

- On the site, write each card picture as a separate file under `<slug>/img/` (PNG; WebP when it is at least 30%
  smaller and looks the same), not as base64 in the HTML. Reason: the pages hold 4 MB of base64 today; separate files
  with lazy loading make phones faster.
- Keep the resolution of the local page. Do not crop more and do not add the full page.
- Task 5 uses `data/test-locked/images/Txx.png` (150 DPI page images). Copy them; do not render new ones.
- The site holds only the crops and page images that the local pages show today. It never holds a PDF or a whole book.

### 4.5 Rules box (from the speaker's rulings; Claude checks the wording)

- Write the letters as the picture shows them.
- Spaces follow meaning. Put a space between two words even when the print joins them.
- Put a space after ۔ and after ،.
- ن with a small v on top is ݨ. ل with a small v on top is ڵ.
- ھ (do-chashmi he) is a different letter from ہ. Keep the one the print shows.
- ک and ك are the same letter, ہ and ه are the same letter: either is fine.
- Keep zer, zabar and pesh where the print shows them.
- If you cannot read a word, choose **Not sure**, or in task 5 write `[[...]]` around it.
- Task 5 also: `[...]` for a picture or ornament; page numbers and headers as printed.

The keyboard: a short line on how to type ݨ and ڵ, and copy buttons for ݨ, ڵ, ھ, ۔, ، above each text box (a tap
puts the letter at the cursor). Many Urdu phone keyboards do not have ݨ and ڵ.

### 4.6 How work comes back

- New file `.github/ISSUE_TEMPLATE/review-submission.yml` (GitHub issue form). Title "Review work: <task>". Fields:
  - Name or nickname (text, required).
  - Task (dropdown of the published tasks).
  - The file (textarea; text says "Drag the file here, or press the paper clip").
  - Notes (optional).
  - Checkbox, required: "I agree that my labels are shared under CC BY-NC 4.0 as part of the Gojri AI project, with my
    name or nickname as credit."
  - Label `review-submission`.
- `.github/ISSUE_TEMPLATE/config.yml`: keep blank issues on.
- The site links to `https://github.com/jaslam94/gojri-ai/issues/new?template=review-submission.yml&task=<slug>`
  (issue forms fill a field from a URL parameter with the field id; give the dropdown the id `task`).
- Do not put the user's email address on the site or in the repository.
- Intake script `scripts/review_site/intake.py <file> --task <slug> --name <name>`:
  - checks that the file is valid JSON with the structure of that task (card ids known, mark values known),
  - copies it to `data/reviews/contrib/<slug>/<name>_<YYYYMMDD>.json`,
  - prints a summary (cards marked, how many of each mark).
  - The user decides which submissions to take in; the script does not run on its own.
- Agreement script `scripts/review_site/agree.py <file A> <file B> --task <slug>`: per card, do the two marks agree,
  do the two texts agree (letters, spaces, marks counted apart, with ک/ك and ہ/ه folded as in the scorers). Prints
  the cards that differ, for the speaker to rule on.

### 4.7 Who decides

- The speaker's labels stay the reference. A helper's labels go to `data/reviews/contrib/`, never over the speaker's
  files.
- Tasks 1 (gold v) and 5 (test pages) change gold text. A helper's work there is a second opinion. Only the speaker's
  rulings go into `data/gold/` and `data/test-locked/gold/`.
- For the other tasks, a helper's labels count as truth only after the speaker accepts them. First step for a new
  helper: the same cards as the speaker for one task, then `agree.py` (the speaker can do task 2 or task 4 too).
- Credit: a helper whose work is used is named (name or nickname, as on the issue) in `data/reviews/contrib/README.md`
  and in the card of any dataset release that uses the work.

### 4.8 Credits on the site

Every task page has a "Source" line at the top and a credits section at the bottom. Each card shows its book and page.

| Task | Credit |
|---|---|
| 1 | Book title and page of each gold page, from `data/gold/candidates.csv` and the gold card (`data/gold/README.md`) |
| 2 | *Gojri Afsana* and *Zanbeel*, with the credit line from `data/pdf-corpus/CREDITS.tsv` |
| 3 | *Kahawat Kosh*, credit line from `CREDITS.tsv` |
| 4 | *Concise Gojri-English Dictionary*, Dr. M. R. Anjum Awan |
| 5 | Each of the 20 books in `data/test-locked/pages.tsv`, with its credit line from `CREDITS.tsv` |
| 6 | Gojri Zuban o Adab (gojrizubanoadab.blogspot.com, Abrar Hussain Gujjar) and Rang-e-Watan (rungewatan.blogspot.com, poet Chaudhry Hasan-ud-Din); each card links to its post URL (already in `sample.json`) |
| 7 | Forum for Language Initiatives (FLI), Gojri Literature Corpus, Mozilla Data Collective, CC BY-NC 4.0 (only if the user says yes) |

Plus on every page:
- "Copyright of each book stays with its authors and publishers. These excerpts are shown only so that volunteers
  can check the text. The page comes off the site when the review is done."
- "To ask for removal, open an issue at github.com/jaslam94/gojri-ai."
- `CREDITS.tsv` gives the credit lines as helpers; the title page is the authority. Many lines are generic
  ("Anjum Shanasi-linked publications where applicable"). Before publish, Claude lists for the user the author and
  title shown on the title page of each book used in tasks 2, 3 and 5 (Claude reads the title pages), and the user
  confirms. The site uses the confirmed lines.

### 4.9 Hosting

- Branch `gh-pages`, orphan (no history from `main`), holds only the built site. `main` gets the code, the issue
  form and the docs, but no pictures.
- Script `scripts/review_site/publish_site.py`:
  - `--dry-run` (default): builds, runs the checks, lists the files and the total size, makes no git change.
  - `--push`: makes a git worktree of `gh-pages` under `local/tmp/gh-pages-worktree/`, replaces its content with
    `local/review-site/`, adds `.nojekyll`, commits ("Review site: <list of tasks>"), and pushes. Only on the user's
    "yes".
  - `--remove <slug>`: takes one task off: removes its folder, removes its card from the start page, commits, pushes.
  - `--takedown-all`: replaces the branch with a one-page "Review is closed, thank you" site.
- Turn on Pages once: `gh api -X POST repos/jaslam94/gojri-ai/pages -f "source[branch]=gh-pages" -f "source[path]=/"`.
  The user approves this step. Site address: `https://jaslam94.github.io/gojri-ai/`
  (since 2027-01-02: `https://gojriai.com/`).
- Taking a page off: the files stay in the history of `gh-pages`. To clear the history too, `--takedown-all
  --squash` force-pushes a new orphan commit. Note for the user: copies others have made, or web archives, can stay.
- Size limit to check: GitHub Pages site under 1 GB, branch push under 100 MB per file. Expected total: under 25 MB.

## 5. Phases

Each phase ends with a short report to Claude: what changed, the check results, open questions. Claude reviews before
the next phase.

**Phase 1. Shell and one page (task 2, OCR rows).**
- `shell.py`, `--site` in `build_random_ocr_review_batch2.py`, start page with one card.
- Check: the builder without `--site` gives a byte-identical local page (same seed). The site page exports a file
  whose JSON structure equals the old export (same keys, same value types) for the same clicks.
- Claude and the user look at it locally (`py -3 -m http.server -d local/review-site 8765`, bound to 127.0.0.1) on a
  computer and a phone-sized window. The user gives feedback on the look before phase 2.

**Phase 2. The other pages.** Tasks 1, 3, 4, 5, 6 (and 7 only after the user's yes). Same checks per page.

**Phase 3. Send path and intake.** Issue form, `intake.py`, `agree.py`, contributors README. Test `intake.py` and
`agree.py` on files exported by the site pages, and on a real old export where one exists (for example the speaker's
blog-language export, if any; otherwise a file made by clicking).

**Phase 4. Texts.** Rules box, worked examples, credit lines (with the title-page list for the user), Urdu lines
(drafted by Claude, checked by the user), notices.

**Phase 5. Publish (user's yes needed).** `publish_site.py --dry-run`, user check of the dry-run list, then `--push`,
turn on Pages, open the site on a phone, do one card of each task, send one test file through the issue form, run
`intake.py` on it, then close the test issue.

**Phase 6. Docs (same commit as the code, phases 1 to 4; site address after phase 5).**
- `README.md`: a "Help us check Gojri text" section with the site link.
- `CONTRIBUTING.md`: the review site, how work comes back, the CC BY-NC 4.0 agreement, who decides.
- `scripts/README.md`: rows for the four new scripts and the `--site` option.
- `data/reviews/README.md`: the `contrib/` folder.
- `CLAUDE.md` Status, `docs/TIMELINE.md`, `LOG.md`: the site, what is on it, what is not and why.
- When a review is done: `publish_site.py --remove <slug>`, and a line in `LOG.md`.

## 6. Out of scope

- No server, no database, no login. GitHub Pages only.
- No change to the marks structure of any page.
- No new cards, no new samples, no redraw of any sample (the seeds stay).
- No audio.
- No PDFs, no whole pages of a book other than the 20 test pages (task 5) and the gold-page rows already cropped.

## 7. Checks (run by `build_site.py`, all must pass before publish)

1. No local path in any site file: no `D:`, `C:`, `\\Users`, `local/`, `datasets/`, `pdfs/` in HTML, JS or JSON.
2. No email address, no `SAGEMAKER`, no `arn:aws`, no access key pattern.
3. No hidden answers: task 6 holds no `draft` or `score` field (the tagger's tag); task 1 holds no model tag names;
   task 5 holds no OCR output (only the drafts in `data/test-locked/drafts/`). No `sample.json` or `candidates.json`
   on the site.
4. No file over 5 MB; total under 50 MB. No `.pdf`, `.wav`, `.mp3`, `.flac`, `.m4a` file.
5. Every card picture loads (every `src` points to a file that exists). Every task card on the start page links to a
   page that exists.
6. Every task page has a Source line, a credits section, the takedown line and the "comes off the site" notice.
7. Every localStorage key on the site starts with `gojri_review:`, and no two tasks use the same key.
8. Export test: for each task, a headless browser (Playwright or Chrome headless, installed under `local/`) clicks
   three cards in a fixed way and downloads the file; the file passes `intake.py` for that task; its structure equals
   the old local export made by the same clicks.
9. The pages open with no console error in Chrome headless at 390 px and 1280 px wide.
10. No em dash (U+2014) in any interface text (project style rule).

## 8. Risks

- **Phone download and send.** Some phones hide downloads. Mitigation: the "How to send" box with steps for Android and
  iPhone; on phones that support it, a **Share** button (Web Share API with the file) that opens WhatsApp or email
  directly. Fall back to the download when the browser lacks file sharing.
- **Lost work.** `localStorage` is per browser and device. Mitigation: the leave-page warning; the progress line;
  "Save my work" often. A helper can load a saved file back (**Load my saved file** button) to go on on another device.
- **Mixed-quality labels.** Mitigation: section 4.7 (speaker is the reference, agreement check first).
- **Same card done twice by two helpers.** That is fine and useful: `agree.py` compares them.
- **Rights complaint.** Mitigation: credits, the notice, `--remove` and `--takedown-all` take minutes.
- **Test set exposure (task 5).** The 20 test pages and their gold text become public. The user accepted this. The
  locked test rules stay: no design step uses these pages, and the gold text is written before any OCR output for
  them is seen (helpers see only Claude's chat draft, never pipeline output).

## 9. Done means

- The site is live with tasks 1 to 6 (7 if the user says yes), every check of section 7 passes, one test file came
  back through the issue form and passed `intake.py`, and the docs of phase 6 are committed and pushed.

## 10. Check cards and a size limit (added 2026-12-28, user's request)

Why: the site is open to anyone. A helper can make careless or wrong corrections that still pass `intake.py`, because
`intake.py` checks only the file structure. Standard practice in crowd labelling (Zooniverse, Common Voice,
Distributed Proofreaders) is to mix in cards with a known answer, and to ask more than one person per card.

### 10.1 Check cards

- Each task, except task 5, gets hidden check cards: cards that the speaker has already labelled. The page does not
  show which cards are check cards, and it holds no answer.
- Number: 10% of the task cards, at least 3, rounded up. Placed among the task cards at random positions, with a fixed
  seed per task (seed 20261228). Expected: small-v 5, ocr-rows 12, kahawat-errors 3, dictionary-spaces 20,
  blog-language 13.
- Source of each task's check cards (speaker labels only; never a worked example of the site, never a task card):

| Task | Check cards from | Card shows | Known answer |
|---|---|---|---|
| small-v | Gojri-Ghazal gold page 40 (`data/gold/transcriptions/gojri_ghazal/gojri_ghazal_gold.txt`; its ڵ and ݨ follow the speaker's ruling of 2026-11-15): words with ن or ل. Half with the v in the gold text, half without | the printed row with a box on the word, and the word with a v put in (as the task cards do) | yes if the gold word has the v, else no |
| ocr-rows | `data/reviews/random-ocr-rows/review_marks_20261126.json` (Banjara, Dil-Darya; 120 rows) | the row crop and the `ocr` text | `m` and the speaker's `text` |
| kahawat-errors | `data/reviews/kahawat-outliers/review_marks_20261128.json` (Kahawat-Kosh; marked ok or wrong, not unsure) | the field crop and the old text | `m` and `text` |
| dictionary-spaces | `data/reviews/kahawat-spacing/spacing_marks_20261121.json`, dev half only (`split_20261123.json`); the locked half stays out | the idiom crop and the text without the speaker's spaces | the speaker's text |
| blog-language | `data/reviews/prose-language/lang_tags_final_20261124.json` (rows tagged gju or urd only) | the row text | the speaker's tag |
| test-pages | none: one page takes 10 to 20 minutes, so a check page costs too much. A helper's text here is a second opinion only, as before | | |

- Check cards come from other books in four of the five tasks, so a careful helper can guess which cards they are.
  The answers are also public in `data/reviews/` on GitHub. So check cards catch careless and random work, not a
  planned attack. Two-helper agreement and the speaker's acceptance stay the main protection (4.7).
- Card ids of check cards use their own natural ids (for example `Banjara|78|15`). The build fails if a check id
  equals a task card id.
- The answer list is a new tracked file, `scripts/review_site/check_cards.json`, written by `build_site.py` from the
  sources above: task slug, card id, known answer. It is not copied to the site.
- Credits: each check card's book goes into the Source line and the Credits section of the task page, from
  `TITLE-PAGES.tsv`, like every other book.
- Local pages without `--site`: unchanged, byte-identical. Samples and seeds of the tasks: unchanged. Check cards are
  added only in the site build.
- Progress text on the site counts check cards as cards (for example "0 of 49 done"), so the helper sees one number.

### 10.2 Intake with check cards

- `intake.py` splits the helper's file:
  - task cards go to `data/reviews/contrib/<slug>/<name>_<YYYYMMDD>.json`, with exactly the old structure (so the
    existing readers work unchanged),
  - check cards are scored and the score goes to `data/reviews/contrib/<slug>/<name>_<YYYYMMDD>.check.json`.
- Score per check card:
  - small-v and blog-language: the mark equals the known answer.
  - ocr-rows and kahawat-errors: the mark agrees (ok against ok; wrong against wrong), and for wrong cards the text
    equals the speaker's text after the scorers' fold (ک/ك, ہ/ه). Also report letter, mark and space edits apart.
  - dictionary-spaces: the text equals the speaker's text; also report space edits (missing, extra).
  - "Not sure" counts as not answered, not as wrong; report it apart.
- Printed summary, for example: `check cards: 11 of 12 answered, 10 right (91%); not sure 1`.
- Trust rule (the speaker can change the numbers):
  - **trusted for this task:** at least 5 check cards answered and at least 90% right,
  - a trusted helper's card is accepted without a speaker check only when a second trusted helper gives the same
    answer (`agree.py`),
  - every other card goes to the speaker, listed by `agree.py`.
- `intake.py` prints the trust result; it never accepts cards by itself. Accepting stays the speaker's step.

### 10.3 Size limit

- `intake.py` refuses a file larger than 2 MB, before it parses it, with the message "file is larger than 2 MB".
- It also refuses: a text value longer than 5,000 characters (20,000 for test-pages), a control character other than
  tab and newline in a text value, and more card entries than the task has cards plus check cards.
- The site's "Load my saved file" refuses a file larger than 2 MB, with a plain message.
- Expected largest real file: a full test-pages export (20 page texts), far below 2 MB. Measure it in the report.

### 10.4 Checks to add

- Build: check card counts per task as in 10.1; no check id equals a task id; `check_cards.json` is not on the site;
  no site file holds a known answer (search the site for each check card's answer text where it differs from the shown
  text, and for the words "check card").
- Browser: the export of a page with a check card marked holds that card; intake splits it right.
- Intake tests: a file of 2 MB plus one byte; a text of 5,001 characters; a control character; too many entries; a
  file with all check cards right (trusted), and one with half wrong (not trusted).
- F8 (export equality) compares the export without the check cards to the old local export.

### 10.5 Phase

Phase 7: build 10.1 to 10.4, run every check, dry run only. Then Claude reviews, and the user says yes before the
site is pushed again. Docs: `CONTRIBUTING.md` (in plain words: some cards are already checked, so we can see how the
work goes; two people per card where possible), `data/reviews/contrib/README.md` (the split files and the trust
rule), `scripts/README.md`, `LOG.md` after publish.
