# Contributing

Gojri AI welcomes corrections and contributions, most of all from people who speak and read Gojri. The project is
non-commercial. By contributing you agree that your contribution is shared under the project's terms
(`LICENSE` for code, `DATA-NOTICE.md` for data).

> [!IMPORTANT]
> **Gojri speakers: the quickest way to help is the review site,
> [jaslam94.github.io/gojri-ai](https://jaslam94.github.io/gojri-ai/).** No technical skill is needed, and you can
> send your work without a GitHub account. See [Review Gojri text on the review site](#review-gojri-text-on-the-review-site).

## Ways to help

1. **Check Gojri text on the review site** ([jaslam94.github.io/gojri-ai](https://jaslam94.github.io/gojri-ai/)). Short
   tasks in the browser: compare each card with its picture and fix the text. Details:
   [Review Gojri text on the review site](#review-gojri-text-on-the-review-site).
2. **Review machine OCR text.** `data/ocr-output/` holds the OCR text of four full books, mostly unchecked. Compare
   a page with the printed page and send the corrections. Each checked page becomes test data and helps us improve
   and fine-tune the OCR. Instructions: [`data/ocr-output/README.md`](data/ocr-output/README.md).
3. **Report an error in the documents or the data.** A number, a statement or a transcription may be wrong. Open an
   issue with the file, the line, what is wrong, and your evidence.
4. **Check published text.** The dictionary text, the lexicon and the gold pages (links in [`README.md`](README.md))
   were made with AI help and only partly checked by a person.
5. **Share Gojri text or speech** that you have the right to share, or record and validate Gujari sentences on
   [Mozilla Common Voice](https://commonvoice.mozilla.org/).
6. **Improve the code.** Pull requests are welcome. Say what you changed and how you tested it.

## Review Gojri text on the review site

Open the review site at [jaslam94.github.io/gojri-ai](https://jaslam94.github.io/gojri-ai/). Pick a task, compare each card with its picture, and fix
the text or choose a label. The site saves your work in the browser on your device. When you stop, press
**Save my work**.

Some cards in each task are already checked by the speaker, except in the test-pages task. The page does not mark
these cards and holds no answers. They show us how the work goes and help catch mistakes. Treat every card in the
same way. Where possible, two people check the same cards, and the speaker compares their work.

Send the file in one of two ways:

- Open the **How to send** box on the task page and use **Open the send form** (GitHub issue form; needs a free
  GitHub account). Attach the file and fill in your name or nickname and the task.
- Send the file to the person who gave you the link (WhatsApp or email).

By sending labels, you agree that your labels are shared under CC BY-NC 4.0 as part of the Gojri AI project, with your
name or nickname as credit. The speaker's labels in `data/reviews/` are the reference. Helper labels go to
`data/reviews/contrib/`; they count as truth only after the speaker accepts them. Accepted helpers are named in
`data/reviews/contrib/README.md` and in the card of any dataset release that uses their work.

## Rules for Gojri text corrections

- Write letters and marks as printed.
- Put word spaces where the meaning has a word break, even where the print runs words together.
- ك and ک count as the same letter. Write ہ or ھ as the print shows; they are separate letters. Do not use the Arabic
  form ه: inside a word it looks like ھ, so we cannot tell which letter you mean.
- Write ݩ and ڵ where the print shows a small "v" over ن or ل.
- Put a space after ۔ and ،.
- Keep one printed line per row; a TAB separates the two halves of a verse line.
- Use `[...]` to describe a picture or ornament, and `[[...]]` only for a word you cannot read.

## How to send

- **Issue:** [github.com/jaslam94/gojri-ai/issues](https://github.com/jaslam94/gojri-ai/issues). For a text
  correction give the book, the PDF page, the line, the current text and the correct text.
- **Pull request:** edit the file directly. Keep one book per pull request.

Do not include personal data about other people. Authors or publishers who want a book removed can open an issue.
