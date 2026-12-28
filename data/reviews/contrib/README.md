# Helper review contributions

This folder holds label files that helpers send back from the public review site. The intake script
(`scripts/review_site/intake.py`) checks each file and splits it. Task cards go to
`data/reviews/contrib/<task>/<name>_<YYYYMMDD>.json` with the old structure. The hidden check cards are scored and
their score goes to `data/reviews/contrib/<task>/<name>_<YYYYMMDD>.check.json`. The files here are helper labels, not
speaker labels.

## Check cards and trust

Each task except `test-pages` mixes in hidden check cards that the speaker already labelled. The page does not say
which cards they are. Intake reports `check cards: answered of total, right (percent); not sure N`.

- A helper is **trusted for this task** when at least 5 check cards are answered and at least 90% are right. Not sure
  counts as not answered, not as wrong.
- A trusted helper's card is accepted without a speaker check only when a second trusted helper gives the same answer
  (`scripts/review_site/agree.py`).
- Every other card goes to the speaker for a ruling.
- Intake only prints the trust result. The speaker decides what to accept.

Intake refuses a file larger than 2 MB, a text value longer than 5,000 characters (20,000 for `test-pages`), a
control character other than tab and newline in a text value, more card entries than the task cards plus check cards,
and unknown card ids or mark values.

## Agreement

By sending a file through the review site or the review submission issue form, a helper agrees that their labels are
shared under CC BY-NC 4.0 as part of the Gojri AI project, with their name or nickname as credit.

## Speaker labels are the reference

The speaker's labels under `data/reviews/` are the reference. Helper labels never replace a speaker file. A helper's
labels count as truth only after the speaker accepts them. For a new helper, the first step is to compare the same
cards as the speaker for one task with `scripts/review_site/agree.py`, then the speaker rules on the differences.
Tasks 1 (`small-v`) and 5 (`test-pages`) change the checked text. Only the speaker's rulings go into `data/gold/` and
`data/test-locked/gold/`.

## Credit

A helper whose work is used is named (name or nickname, as on the issue or file name) in this README and in the card
of any dataset release that uses the work. Add a line here when the speaker accepts a helper's work.
