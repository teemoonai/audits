# client page template

Every release under `client/teemoon-ios/` and `client/teemoon-android/` has two files:

- `<tag>-<first 7 of the commit>.md` is the **reader page**. It is short and is written to be read on a phone: the verdict, a facts list, and each finding as a short list. It has no tables. Its path never changes, so links to a release keep working.
- `<tag>-<first 7 of the commit>.evidence.md` is the **evidence file**. It is the full record: the summary, the plain-terms findings and all the technical evidence, in the order given under "Order of the record" below.

Nothing is removed from the record to make the reader page shorter. The reader page is cut from the record by a tool and adds no claim of its own.

## The reader page

```
# teemoon for iPhone <version>            (or: teemoon for Android <version>)

## verdict: <CLASS>
the rest of the record's verdict sentence, word for word

- Keys and messages / Open issues / Minor notes / Raised in dated addenda
- Commit: <short> (in full: commit `<full 40-character commit>`) / Build / Not done

## Keys and messages      "Nothing found." when the record says so, then the record's own sentences
                          (from 1.2.0: the record's "### Keys and messages", then its "### Is my data safe?", word for word)
## Open issues            one ### per open finding: severity and a short title, then
                          What can happen / When / Does it affect you? / Fix / [Evidence](…evidence.md#…)
                          (from 1.2.0: the CORE and EDGE findings, under the record's definition of each group)
## Other checks           the minor notes, one short list each
                          (from 1.2.0: first the OUTSIDE findings under the record's definition of that
                          group, then "### Minor notes")
## Fixed since <version>  what the record lists as fixed
## Addenda                one entry per dated addendum: date, severity, one line, evidence link
## Evidence and review    a link to the evidence file and its main sections, and the `reviewed …` lines
```

Do not write the reader page by hand. Write the record, then run:

```
python3 tools/split_page.py --ref <commit that holds the record at the page's path> client/teemoon-ios/<page>.md
python3 tools/check_split.py --ref <the same commit> client/teemoon-ios/<page>.md
```

`split_page.py` replaces the page with the reader page and writes the evidence file beside it. `check_split.py` must print `ok` for the page: every line of the record is in the evidence file, every evidence link resolves, the reader page has no table, no long line and no long heading, and every sentence on it is found word for word in the record.

After the split the evidence file is the record. A published record is corrected only by a dated addendum, never by rewriting it. `tools/check_split.py` accepts two differences from the published record and fails on any other:

- text appended after the record's last line, under a heading `## Addendum YYYY-MM-DD — <what it is about>` (a later addendum is appended below it, under its own such heading);
- a clause appended to the end of the `## verdict: ` line that begins `; see the addendum of YYYY-MM-DD`, with the date of an addendum heading in the record. The class token does not change this way.

`python3 tools/split_page.py --from-evidence <page>` then rebuilds the reader page. With the pointer clause in the verdict, the reader page's facts line reads "Keys and messages: see the addendum of YYYY-MM-DD", linked to the addendum, in place of "nothing found", and "## Keys and messages" opens with "See the addendum of YYYY-MM-DD." in place of "Nothing found."; the record's own sentences follow. The checker prints what it accepted for each such page.

What the tool takes from the record, so the record must have it:

- the `## verdict: ` line: the class token, then ` — `, then the sentence;
- `## Summary` with the three bold paragraphs, and `### Is my data safe?`;
- `## What was found, in plain terms`: one `###` per finding, its heading ending in brackets with the severity and the status, as in `(low severity, accepted)`; a fixed finding's heading starts with `Fixed:`; the minor notes are one `###` with a table;
- the technical `### Findings`, one `###` per finding in the same order as the plain-terms findings, each heading starting with `MEDIUM`, `LOW`, `INFO` or `FIXED`, so that each plain-terms finding gets a link to its evidence;
- from 1.2.0: `### Keys and messages` as the first plain-terms subsection; under `### Findings`, an opening sentence that defines each group as `NAME (what it asks)`, and the group headings `#### CORE`, `#### EDGE`, `#### OUTSIDE`, `#### Fixed` with the finding headings below them. The tool places each open finding by the group its heading stands under and prints the words inside those brackets as the line above the group, so they must read as a plain label;
- each dated addendum under a heading that starts with `Addendum` and holds its date.

A page with no plain-terms section (1.0.0 to 1.0.6) gets a reader page with the verdict, the facts list and the finding titles with their evidence links only. Nothing is written for it.

## Order of the record (the evidence file)

The top of the record is for someone who uses the app, and it is what the reader page is cut from. The bottom is for someone who wants to check the work.

```
# <repo> @ <tag> (<full 40-character commit>) — <version> (<build>)

## verdict: <CLASS> — <one plain sentence>

## Summary
**What was checked.**   one short paragraph
**What was found.**     one short paragraph
**What was not checked.** one short paragraph
### Is my data safe?    two sentences

## What was found, in plain terms        (the order from 1.2.0 on)
### Keys and messages    the core question first: can a key or message text reach a place
                         the user did not intend. "Nothing found." or what was found.
### <one per open finding at LOW or above, the one users should know about first>
- What can happen / When / Does it affect you? / Planned fix
                         first the findings that weaken the seal or send a key over an unpinned
                         path (CORE, EDGE), then those outside the core (OUTSIDE)
### Other checks         one sentence, then a table of the minor notes
### Fixed: <…> (low severity in <previous version>)      one per fixed finding

## How to check this yourself
the git ls-remote command for the tag, and the commit it should print

## Technical evidence
**Verdict as recorded.** the full verdict sentence
identity table · withdrawn-candidate history · what changed · traces ·
build configuration · sweep · prior claims · findings (from 1.2.0 grouped
#### CORE, #### EDGE, #### OUTSIDE, #### Fixed) · residuals ·
not traced · controls · verdict · mutation checks · runtime
```

## Rules for the part above "Technical evidence"

1. **No commit ids and no internal terms** in the Summary or the plain-terms findings. Not "orchestrator", "sink sweep", "carried", "mutants", "H1–H5", "deployed: ON", or a severity code alone. Say "low severity" and "minor note". The commit appears in the title and in "How to check this yourself", where it is the point.
2. **Claim no more than the evidence shows.** "No way was found" is the claim, never "there is no way". Say that this is teemoon's own AI-assisted review. Say what was not checked in the third paragraph, in words a user understands (no physical phone, a test build, a library not read).
3. **End-to-end encryption means near.ai's attested secure enclaves only.** Do not let the phrase cover other providers, your own computer or the phone.
4. **Words come from the lexicon.** Check against `marketing/LEXICON.md` in teemoon-web (read it from `origin/main`): provider, model, the operator, attested, secure enclave, "sealed so only the model can read it", near.ai in lowercase. Never "impossible", "zero-trust", "the only provider", or a blanket "nothing leaves your device".
5. **Each finding answers four questions:** what can happen, when, does it affect you, and the planned fix. If no fix is scheduled, say "None scheduled". Do not write a fix as planned unless the maintainer has said so; a reviewer's suggestion is "proposed".
6. **Lead with the finding a user should act on or know about**, usually an accepted open one. Fixed findings from the previous release are one sentence in "What was found".
7. **People are not named.** Write "the maintainer", as the app repositories do.
8. **The plain-terms findings keep the order of the technical findings**, so a reader can match them.

## Rules that keep the tools working

- The `## verdict: ` line stays directly under the title, in the record and on the reader page. `tools/client_drift.py` reads it from the reader page.
- The identity table writes the pinned commit as: commit, a space, then the 40 characters in backticks, with no bold. The reader page's facts list repeats it in that form, and `tools/client_drift.py` reads the first such match on the reader page, so nothing above the identity table may use that form for another commit.
- The file names are `<tag>-<first 7 of the commit>.md` and `<tag>-<first 7 of the commit>.evidence.md`. `tools/client_drift.py` reads only the first.
- A link to a heading inside a release goes to the evidence file (`….evidence.md#…`); a link to the release goes to the reader page.
- Headings in the evidence file are not reworded after publication: the reader page and other pages link to their anchors.

## Before publishing

- `git ls-remote` the public repository and require the tag to peel to the audited commit. Record the check in the identity row.
- Check line counts after any scripted edit, and run `python3 tools/check_split.py --all`.
- Publish only on the maintainer's own word.
