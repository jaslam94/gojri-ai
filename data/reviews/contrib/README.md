# Helper review contributions

This folder holds label files that helpers send back from the public review site. The intake script
(`scripts/review_site/intake.py`) checks each file and copies it to `data/reviews/contrib/<task>/<name>_<YYYYMMDD>.json`.
The files here are helper labels, not speaker labels.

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
