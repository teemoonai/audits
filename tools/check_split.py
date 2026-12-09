#!/usr/bin/env python3
"""Check the reader page and evidence file that tools/split_page.py wrote.

    python3 tools/check_split.py --all
    python3 tools/check_split.py client/teemoon-ios/v1.1.1-fbadfad.md

Per page, against the ORIGINAL page read from git (default ref: origin/main;
where the page is already split at that ref, the original is its evidence
file there without the two lines the split added; a page the ref does not
hold yet is read the same way from HEAD, and a note says so):

  (a) evidence   every non-blank line of the original is in the evidence
                 file, in the original order, and the file is the original
                 under its two new first lines. The one permitted difference
                 is a link to an anchor in another client page, pointed at
                 that page's evidence file; such lines are counted.
  (b) links      every evidence link on the reader page, and every link
                 from an evidence file into another one, resolves to a real
                 heading anchor (GitHub's slug rule, tools/index_page.py
                 `slug`, with an underscore inside a code span kept as GitHub
                 keeps it).
  (c) shape      the reader page has no table, no heading over 120
                 characters, no line over 400 characters as rendered (link
                 targets not counted; the longest raw line is printed), a
                 plain title, and one `## verdict:` heading holding only the
                 class token.
  (d) sizes      lines and bytes of original, reader and evidence.
  (e) wording    every line of the reader page is either one of the fixed
                 structural lines, or a label followed by text found word
                 for word in the original (white space and letter case
                 aside). Nothing else passes.
  (f) tools      tools/client_drift.py still reads the same commit and
                 class from the reader page as from the original.
  (h) addenda    a published record is corrected only by dated addenda. The
                 record in the working tree may differ from the one at the
                 ref in two ways, and anything else fails: text appended
                 after its last line that begins with a heading
                 "## Addendum YYYY-MM-DD — …", every later appended heading
                 of level 1 or 2 being such a heading too; and a verdict
                 line that is the published line plus a clause appended at
                 its end beginning "; see the addendum of YYYY-MM-DD", the
                 date being that of an addendum heading in the record, the
                 class token unchanged. What is accepted is printed as a
                 note, and checks (a) to (g) then read the working-tree
                 record. On a plain page a pointer in the verdict requires
                 the facts line "Keys and messages: see the addendum of
                 <that date>", linked to that addendum's heading; without a
                 pointer that line is not allowed. The same pairing holds
                 under "## Keys and messages": with a pointer, the line
                 "See the addendum of <that date>." linked to the addendum,
                 and no "Nothing found." of the tool's own. The rule is
                 `accepted_changes` in tools/split_page.py, which the
                 splitter applies too. Server pages are not covered: there
                 the record must equal the ref's byte for byte, because the
                 verdict line and the finding headings are what index.json
                 serves to the apps.
  (g) groups     only where the original's plain-terms section opens with
                 "### Keys and messages" (1.2.0 on): that subsection is no
                 issue on the reader page and "## Keys and messages" holds
                 its text, then the whole "### Is my data safe?" paragraph
                 where the original has one, and nothing else; every finding under "## Open
                 issues" or "## Other checks" links to a finding heading,
                 stands in the section its group in the original puts it in
                 (OUTSIDE under "Other checks", any other group under "Open
                 issues"), and the line above each group is the original's
                 own definition of that group.

A SERVER page (under images/, manifests/ or os/, split by
tools/split_server_page.py) is checked by the same letters, with (f) the
part that matters most, because the apps read these pages through index.json:

    python3 tools/check_split.py --server      # every split server page
    python3 tools/check_split.py --all         # those, then the client pages
    python3 tools/check_split.py images/docker.io/<repo>/sha256-<64 hex>.md

  (a) evidence   the evidence file is its two first lines plus the original,
                 byte for byte, and has exactly four lines more. The one
                 permitted difference is a link to a section anchor of a
                 server page, pointed at that page's evidence file; such
                 lines are counted.
  (b) links      every reader link into the evidence file resolves to a real
                 heading anchor there (GitHub's rule as split_server_page.py
                 `gh_slug` computes it).
  (c) shape      as above, and the verdict heading holds the class token only.
  (d) sizes      bytes of original, reader and evidence.
  (e) wording    every reader line is a fixed structural line, a short title
                 cut from the original heading it stands for, or text found
                 word for word in the original (link targets aside).
  (f) index      what tools/index_page.py now derives for the page (verdict,
                 class, exposure, findings, checked) equals the entry in
                 index.json at the ref; every finding anchor there has
                 exactly one `<a id="…">` target on the reader page, in front
                 of the entry cut from that finding's heading; no reader
                 heading takes one of those anchors by itself; and
                 tools/prep_drift.py reads the same review date.

Exit status 1 if any page fails.
"""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json  # noqa: E402
import index_page  # noqa: E402
import split_page  # noqa: E402
import split_server_page as ssp  # noqa: E402
from index_page import slug as index_slug  # noqa: E402

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE_DIRS = ("client/teemoon-ios", "client/teemoon-android")
PAGE_RE = re.compile(r"^(?:(tf)-|v)(\d+\.\d+\.\d+)(?:-(\d+))?-([0-9a-f]{7,})\.md$")
COUNTS = r"\d+ (?:critical|high|medium|low)(?:, \d+ (?:high|medium|low))*"
SEV = r"(?:Critical|High|Medium|Low|Minor note|Fixed|Issue)"
KEYS_ITEM, OUTSIDE_GROUP = "Keys and messages", "OUTSIDE"
SECTION_HEADINGS = {"Keys and messages", "Open issues", "Other checks", "Fixed", "Addenda", "Evidence and review"}
FIXED_LABELS = {"What can happen:", "When:", "Does it affect you?", "Fix:", "Severity and status:",
                "Status as recorded:", "Not done:"}
POINTER_LINE = re.compile(r"\[See the addendum of (\d{4}-\d{2}-\d{2})\]\(([^)#\s]*)#([^)\s]*)\)\.")
LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]*)\)")


def git_show(ref, path):
    return subprocess.run(["git", "-C", REPO_ROOT, "show", f"{ref}:{path}"],
                          check=True, capture_output=True, text=True).stdout


def has(ref, path):
    return not subprocess.run(["git", "-C", REPO_ROOT, "cat-file", "-e", f"{ref}:{path}"], capture_output=True).returncode


def list_pages(ref):
    """Release pages at `ref`, and those only HEAD has yet (a new release on a work branch)."""
    out = []
    for d in PAGE_DIRS:
        names = set()
        for r in (ref, "HEAD"):
            names |= set(subprocess.run(["git", "-C", REPO_ROOT, "ls-tree", "--name-only", f"{r}:{d}"],
                                        capture_output=True, text=True).stdout.split("\n"))
        out += [f"{d}/{n}" for n in sorted(names) if PAGE_RE.match(n)]
    return out


def original_text(ref, path, all_pages):
    """The published page before the split: itself at `ref`, or, once split there, its evidence file without the two
    added lines. Never the working tree: check_page applies the addendum rule to what differs.

    A page that `ref` does not hold yet is read the same way from HEAD."""
    epath = path[:-3] + ".evidence.md"
    if not has(ref, path):
        ref = "HEAD"
    if not has(ref, epath):
        return git_show(ref, path)
    text = git_show(ref, epath)
    m = re.match(r"^# Evidence: [^\n]*\n\n\[Back to the reader page\]\([^)\n]*\)\n\n", text)
    names = "|".join(re.escape(os.path.basename(p)[:-3]) for p in all_pages)
    return re.sub(rf"\]\(((?:[^)\s#]*/)?)({names})\.evidence\.md#", r"](\1\2.md#", text[m.end():])


def anchors_of(text):
    """Every heading anchor GitHub gives the file."""
    seen, out, fence = {}, set(), False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        m = None if fence else re.match(r"^#{1,6} +(.*?)\s*$", line)
        if m:
            # index_page.slug drops every underscore; GitHub keeps one inside a code span.
            kept = re.sub(r"`[^`]*`", lambda c: c.group(0).replace("_", "UNDERSCOREKEPT"), m.group(1))
            out.add(index_slug(kept, seen).replace("underscorekept", "_"))
    return out


def norm(text):
    return re.sub(r"\s+", " ", text).strip().casefold()


def repointed(line, names):
    def sub(m):
        return f"]({m.group(1)}{m.group(2)[:-3]}.evidence.md#" if m.group(2) in names else m.group(0)
    return re.sub(r"\]\(((?:[^)\s#]*/)?)([^)\s#/]+\.md)#", sub, line)


def expected_title(path, all_pages):
    m = PAGE_RE.match(os.path.basename(path))
    ios = "/teemoon-ios/" in path
    title = f"teemoon for {'iPhone' if ios else 'Android'} {m.group(2)}"
    if m.group(1):
        return title + f" (TestFlight build {m.group(3)})"
    twins = [p for p in all_pages if os.path.dirname(p) == os.path.dirname(path)
             and PAGE_RE.match(os.path.basename(p)).group(2) == m.group(2)]
    return title + (f" ({m.group(3)})" if not ios and len(twins) > 1 else "")


def check_wording(reader, original, path, title, problems):
    """(e): every reader line is structural, or a label plus text cut from the original."""
    hay = norm(original)
    base = os.path.basename(path)
    ev = base[:-3] + ".evidence.md"
    labels_in_original = {m + ":" for m in re.findall(r"\*\*([^*\n]{1,60}?)\.\*\*", original)}

    def found(text):
        text = re.sub(r" …$", "", text.strip())
        return not text or norm(text) in hay

    grouped = bool(keys_subsection(original))
    pointer = split_page.verdict_pointer(original)
    plain = bool(re.search(r"^## Summary$", original, re.M) and re.search(r"^## What was found, in plain terms$", original, re.M))
    keys_fact, keys_line = [], []
    codes = {"Critical": "CRITICAL", "High": "HIGH", "Medium": "MEDIUM", "Low": "LOW", "Minor note": "INFO"}
    heads = [h for h in original.split("\n") if h.startswith("#")]

    def severity_ok(word, text):
        """The original has a heading that holds this title and gives it this severity."""
        code, text = codes.get(word), norm(re.sub(r" …$", "", text.strip()))
        if not code:
            return word == "Fixed" and any(text in norm(h) and "FIXED" in h for h in heads)
        return any(text in norm(h) and (f"{code.lower()} severity" in h or re.match(rf"^#+ {code}\b", h)
                                        or f"({code} at" in h) for h in heads)

    def bad(n, line, why):
        problems.append(f"(e) line {n}: {why}: {line[:90]}")

    for n, raw in enumerate(reader.split("\n"), 1):
        s = raw.strip()
        if not s:
            continue
        if s.startswith("#"):
            level, text = re.match(r"^(#+) (.*)$", s).groups()
            if level == "#":
                ok = text == title
            elif text.startswith("verdict: "):
                ok = True                                   # shape is checked in (c)
            elif level == "##":
                m = re.match(r"^Fixed since (\d+\.\d+(?:\.\d+)?)$", text)
                ok = text in SECTION_HEADINGS or bool(m and f"in {m.group(1)})" in original)
            elif text == "Minor notes":
                ok = grouped                                # the notes under "Other checks" after its findings
            else:
                m = re.match(rf"^({SEV}): (.*)$", text)
                ok = bool(m) and severity_ok(m.group(1), m.group(2))
            if not ok:
                bad(n, s, "heading is not structural and not cut from the original")
            continue
        s = re.sub(r"^(?:- |\d+\. )", "", s)
        m = POINTER_LINE.fullmatch(s)
        if m:                                               # under "## Keys and messages", with the verdict's pointer only
            if not (plain and m.group(1) == pointer and m.group(2) == ev
                    and m.group(3) in addendum_anchors(original, title, pointer)):
                bad(n, s, "no such pointer in the verdict, or the link is not that addendum's heading")
            keys_line.append(n)
            continue
        if s in ("Nothing found.",):
            if plain and pointer and not grouped:
                bad(n, s, f"the verdict points to the addendum of {pointer}")
            if not re.search(r"No API key and no message was found|No way was found for the app to pass", original):
                bad(n, s, "the original does not say so")
            continue
        if s == f"Details are in the [evidence file]({ev}).":
            continue
        m = LINK.fullmatch(s)
        if m:
            if not (m.group(1) in ("Evidence", "Full evidence") or found(m.group(1))):
                bad(n, s, "link text is not from the original")
            continue
        m = re.match(r"^\*\*([^*]+)\*\*\s*(.*)$", s)
        if not m:
            if not found(s):
                bad(n, s, "text is not in the original")
            continue
        label, value = m.groups()
        if label == "Keys and messages:":
            m2 = re.fullmatch(r"\[see the addendum of (\d{4}-\d{2}-\d{2})\]\(([^)#\s]*)#([^)\s]*)\)", value)
            if m2:                                          # only with the verdict's pointer, to that addendum's heading
                ok = plain and m2.group(1) == pointer and m2.group(2) == ev and m2.group(3) in addendum_anchors(
                    original, title, pointer)
            else:
                ok = not (plain and pointer) and (value == "see the verdict above" or (
                    value == "nothing found" and bool(re.search(
                        r"No API key and no message was found|No way was found for the app to pass", original))))
            keys_fact.append(n)
        elif label == "Open issues:":
            ok = bool(re.fullmatch(COUNTS + r"|none listed|see \[Findings\]\([^)]*\)(, \[Findings\]\([^)]*\))*", value))
        elif label in ("Minor notes:", "Fixed:"):
            ok = value.isdigit()
        elif label == "Raised in dated addenda:":
            ok = bool(re.fullmatch(COUNTS, value))
        elif label == "Commit:":
            m2 = re.fullmatch(r"([0-9a-f]{7})(?: \(in full: commit `([0-9a-f]{40})`\))?", value)
            ok = bool(m2) and f"-{m2.group(1)}.md" in base and (not m2.group(2) or (
                m2.group(2).startswith(m2.group(1)) and m2.group(2) in original))
        elif label == "Build:":
            ok = value.isdigit() and (f"({value})" in original or f"-{value}-" in base)
        elif label == "Not done:" and value.startswith("see ["):
            ok = all(found(t) for t, _ in LINK.findall(value))
        elif label in FIXED_LABELS or label in labels_in_original:
            ok = found(value)
        elif re.fullmatch(rf"{SEV}:", label):
            ok = severity_ok(label[:-1], value)
        elif re.fullmatch(rf"(?:\d{{4}}-\d{{2}}-\d{{2}}|Addendum)?(?: · )?(?:{SEV}|{COUNTS})?:", label):
            date = re.match(r"\d{4}-\d{2}-\d{2}", label)
            ok = found(value) and (not date or date.group(0) in original)
        else:
            ok = False
        if not ok:
            bad(n, raw.strip(), "label or its text is not allowed")
    if plain and pointer and not keys_line:
        problems.append(f"(e) the verdict points to the addendum of {pointer}; \"## Keys and messages\" has no "
                        f"\"See the addendum of {pointer}.\" line")
    if plain and pointer and not keys_fact:
        problems.append(f"(e) the verdict points to the addendum of {pointer}; the facts list has no "
                        f"\"Keys and messages: see the addendum of {pointer}\" line")


def addendum_anchors(original, title, date):
    """Evidence-file anchors of the record's `## Addendum <date> …` headings."""
    seen, out, fence = {}, set(), False
    index_slug("Evidence: " + title, seen)
    for line in original.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        m = None if fence else re.match(r"^(#{1,6}) +(.*?)\s*$", line)
        if m:
            kept = re.sub(r"`[^`]*`", lambda c: c.group(0).replace("_", "UNDERSCOREKEPT"), m.group(2))
            a = index_slug(kept, seen).replace("underscorekept", "_")
            if m.group(2).startswith(f"Addendum {date}"):
                out.add(a)
    return out


def keys_subsection(original):
    """The body of "### Keys and messages" where it opens the plain-terms section, else ""."""
    m = re.search(rf"^## What was found, in plain terms\n\s*### {KEYS_ITEM}\n(.*?)(?=^#)", original, re.M | re.S)
    return m.group(1) if m else ""


def check_groups(reader, original, title, problems):
    """(g): the 1.2.0 shape. Each reader finding is placed and labelled by the original's own grouping."""
    keys = keys_subsection(original)
    if not keys:
        return
    # the original: every heading's anchor as in the evidence file, and each finding heading's group
    seen, fence, group, in_findings, intro, at = {}, False, None, False, "", {}
    index_slug("Evidence: " + title, seen)
    for line in original.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else re.match(r"^(#{1,6}) +(.*?)\s*$", line)
        if not m:
            if in_findings and group is None and not at:
                intro += " " + line
            continue
        level, text = len(m.group(1)), m.group(2)
        kept = re.sub(r"`[^`]*`", lambda c: c.group(0).replace("_", "UNDERSCOREKEPT"), text)
        anchor = index_slug(kept, seen).replace("underscorekept", "_")
        if level == 3 and text == "Findings":
            in_findings = True
        elif in_findings and level == 4:
            d = re.search(rf"\b{re.escape(text)} \(([^()]*)\)", intro)
            group = (text, d.group(1) if d else None)
        elif in_findings and re.match(r"^(CRITICAL|HIGH|MEDIUM|LOW|INFO|FIXED)\b", text):
            at[anchor] = (group, text)
        elif in_findings and level <= 3:
            in_findings = False
    m = re.search(r"^### Is my data safe\?\n(.*?)(?=^#)", original, re.M | re.S)
    safe = norm(m.group(1)) if m else ""
    section, entry, shown, last_text, keys_hay = None, None, {}, None, norm(keys)
    keys_lines = []

    def close(n):
        if entry and not entry[2]:
            problems.append(f"(g) line {entry[0]}: finding has no link to a finding heading: {entry[1][:60]}")

    for n, raw in enumerate(reader.split("\n"), 1):
        s = raw.strip()
        if not s:
            continue
        if s.startswith("## "):
            close(n)
            section, entry, last_text = s[3:], None, None
            continue
        if s.startswith("### "):
            close(n)
            if KEYS_ITEM in s:
                problems.append(f"(g) line {n}: \"{KEYS_ITEM}\" is listed as an issue")
            entry = None if s == "### Minor notes" else [n, s, False, last_text]
            if s == "### Minor notes" and section != "Other checks":
                problems.append(f"(g) line {n}: minor notes outside \"Other checks\"")
            continue
        if section == KEYS_ITEM and POINTER_LINE.fullmatch(s):
            continue                                 # the verdict's pointer, checked in (e)
        if section == KEYS_ITEM:
            keys_lines.append(norm(re.sub(r"^- ", "", s)))
        if section == KEYS_ITEM and keys_lines[-1] not in keys_hay and keys_lines[-1] not in (safe or " "):
            problems.append(f"(g) line {n}: not from the original's \"### {KEYS_ITEM}\": {s[:60]}")
        if section in ("Open issues", "Other checks") and entry is None and not raw.startswith((" ", "-")) \
                and not re.match(r"^\d+\. ", s):
            last_text = (n, s)
        m = re.fullmatch(r"- \[Evidence\]\([^)#]*#([^)]*)\)", s)
        if not (m and entry and section in ("Open issues", "Other checks")):
            continue
        entry[2] = True
        group, heading = at.get(m.group(1), (None, None))
        code = re.match(r"^### (\w+)", entry[1]).group(1).upper()
        if heading is None or not heading.startswith(code):
            problems.append(f"(g) line {entry[0]}: its link is not a {code} finding heading of the original")
            continue
        if group is None:
            problems.append(f"(g) line {entry[0]}: its finding heading stands under no group in the original")
            continue
        if (group[0] == OUTSIDE_GROUP) != (section == "Other checks"):
            problems.append(f"(g) line {entry[0]}: a finding of group {group[0]} under \"{section}\"")
        if group[0] not in shown:
            label = entry[3]
            shown[group[0]] = label
            if not group[1] or not label or norm(label[1]) != norm(group[1]):
                problems.append(f"(g) line {entry[0]}: the line above the first {group[0]} finding is not the "
                                f"original's definition of {group[0]}")
    close(0)
    joined = " ".join(keys_lines)
    if not joined.startswith(norm(keys)):
        problems.append(f"(g) \"## {KEYS_ITEM}\" does not open with the original's \"### {KEYS_ITEM}\" in full")
    if safe and not joined.endswith(safe):
        problems.append(f"(g) \"## {KEYS_ITEM}\" does not end with the original's \"Is my data safe?\" paragraph in full")
    if not shown:
        problems.append("(g) no grouped finding on the reader page")


def check_page(path, ref, all_pages, anchors):
    problems, notes = [], []
    names = {os.path.basename(p) for p in all_pages}
    original = original_text(ref, path, all_pages)
    if not has(ref, path):
        notes.append(f"not at {ref} yet: the original is read from HEAD")
    epath = path[:-3] + ".evidence.md"
    try:
        reader = open(os.path.join(REPO_ROOT, path)).read()
        evidence = open(os.path.join(REPO_ROOT, epath)).read()
    except FileNotFoundError as e:
        return [f"missing file: {e.filename}"], notes, None
    title = expected_title(path, all_pages)

    # (h) a published record changes by dated addenda only; what is accepted becomes the original below
    head = re.match(r"^# Evidence: [^\n]*\n\n\[Back to the reader page\]\([^)\n]*\)\n\n", evidence)
    working = split_page.record_of(epath, evidence, all_pages) if head else original
    if working != original:
        accepted, wrong = split_page.accepted_changes(original, working)
        problems += [f"(h) {x}" for x in wrong]
        if not wrong:
            notes.append(f"accepted against the published record: {'; '.join(accepted)}")
            original = working

    # (a) nothing deleted
    elines = evidence.split("\n")
    eset, pos, moved, missing, order = set(elines), 0, 0, 0, True
    for line in original.split("\n"):
        if not line.strip():
            continue
        want = line
        if line not in eset:
            want = repointed(line, names)
            if want == line or want not in eset:
                missing += 1
                continue
            moved += 1
        try:
            pos = elines.index(want, pos) + 1
        except ValueError:
            order = False
    if missing:
        problems.append(f"(a) {missing} original line(s) are not in the evidence file")
    if not order:
        problems.append("(a) the evidence file is not in the original order")
    head = f"# Evidence: {title}\n\n[Back to the reader page]({os.path.basename(path)})\n\n"
    if evidence != head + "\n".join(repointed(x, names) for x in original.split("\n")):
        problems.append("(a) the evidence file is not its two first lines plus the original")
    if moved:
        notes.append(f"{moved} line(s) with a link repointed to another page's evidence file")

    # (b) links
    here = os.path.dirname(path)
    n_links = 0
    for source, text in ((path, reader), (epath, evidence)):
        for _, target in LINK.findall(text):
            if ".evidence.md" not in target:
                continue
            file, _, frag = target.partition("#")
            full = os.path.normpath(os.path.join(here, file))
            if full not in anchors:
                problems.append(f"(b) {os.path.basename(source)}: no such evidence file: {file}")
            elif frag and frag not in anchors[full]:
                problems.append(f"(b) {os.path.basename(source)}: no heading for #{frag[:70]}")
            n_links += source == path
    if not n_links:
        problems.append("(b) the reader page has no evidence link")

    # (c) shape
    rlines = reader.split("\n")
    if rlines[0] != f"# {title}" or re.search(r"[0-9a-f]{7,}|/", rlines[0]):
        problems.append(f"(c) title is not the plain name: {rlines[0][:80]}")
    verdicts = [x for x in rlines if x.startswith("## verdict:")]
    if len(verdicts) != 1 or not re.fullmatch(r"## verdict: [A-Z][A-Z-]*", verdicts[0]):
        problems.append("(c) the verdict heading is not the class token alone")
    if rlines[2:3] != verdicts:
        problems.append("(c) the verdict heading is not directly under the title")
    longest_raw = max(map(len, rlines))
    for n, line in enumerate(rlines, 1):
        if line.lstrip().startswith("|"):
            problems.append(f"(c) line {n}: table row")
        if line.startswith("#") and len(line.lstrip("# ")) > 120:
            problems.append(f"(c) line {n}: heading of {len(line)} characters")
        shown = LINK.sub(lambda m: m.group(1), line)
        if len(shown) > 400:
            problems.append(f"(c) line {n}: {len(shown)} characters as rendered")
    if longest_raw > 400:
        notes.append(f"longest raw line {longest_raw} (a link target; 400 or less as rendered)")

    # (e) wording
    check_wording(reader, original, path, title, problems)

    # (g) the 1.2.0 grouping
    check_groups(reader, original, title, problems)

    # (f) what tools/client_drift.py reads
    sha_o = re.search(r"commit `([0-9a-f]{40})`", original)
    sha_r = re.search(r"commit `([0-9a-f]{40})`", reader)
    if sha_o and (not sha_r or sha_r.group(1) != sha_o.group(1)):
        problems.append("(f) the first pinned commit on the reader page is not the original's")
    cls = re.search(r"^## verdict: ([A-Z][A-Z-]*)", original, re.M)
    if not cls or f"## verdict: {cls.group(1)}" not in verdicts:
        problems.append("(f) the class token differs from the original's")

    sizes = [(text.count("\n"), len(text.encode())) for text in (original, reader, evidence)]
    return problems, notes, sizes


def check_repository_links(all_pages):
    """Every link in the repository to an anchor inside a client release page or its evidence file."""
    pages = set(all_pages) | {p[:-3] + ".evidence.md" for p in all_pages}
    cache, bad, n = {}, [], 0
    for root, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in files:
            if not name.endswith(".md"):
                continue
            src = os.path.relpath(os.path.join(root, name), REPO_ROOT)
            for target, frag in re.findall(r"\]\(([^)\s#]+\.md)#([^)\s]+)\)", open(os.path.join(root, name)).read()):
                full = os.path.normpath(target.lstrip("/") if target.startswith("/")
                                        else os.path.join(os.path.dirname(src), target))
                if full not in pages:
                    continue
                n += 1
                if full not in cache:
                    cache[full] = anchors_of(open(os.path.join(REPO_ROOT, full)).read())
                if frag not in cache[full]:
                    bad.append(f"{src}: {target}#{frag[:60]}")
    return n, bad


# ------------------------------------------------------------ server pages

def server_norm(text):
    """For "found word for word": link targets, emphasis marks, white space runs and letter case aside."""
    return re.sub(r"\s+", " ", ssp.unlink(text).replace("*", "")).strip().casefold()


def title_norm(text):
    """A heading as split_server_page shows it in a short title, without the escapes it adds."""
    return server_norm(ssp.plain_title(text).replace("\\", ""))


def uncut(text):
    """A reader run without what a cut adds: the " …" and the emphasis the cut had to close."""
    return re.sub(r"\*+$", "", re.sub(r" …$", "", text.strip())).strip()


def check_server_page(path, ref, ref_index):
    problems, notes = [], []
    original = ssp.original_text(ref, path)
    epath = index_page.evidence_of(path)
    try:
        reader = open(os.path.join(REPO_ROOT, path)).read()
        evidence = open(os.path.join(REPO_ROOT, epath)).read()
    except FileNotFoundError as e:
        return [f"missing file: {e.filename}"], notes, None
    base, ename = os.path.basename(path), os.path.basename(epath)
    olines, rlines = original.split("\n"), reader.split("\n")
    title = ssp.reader_title(olines[0][2:])

    # (a) nothing deleted, nothing changed
    eset = set(evidence.split("\n"))
    moved_text = ssp.repoint(path, original, ref)
    moved = sum(1 for a, b in zip(olines, moved_text.split("\n")) if a != b)
    missing = sum(1 for a, b in zip(olines, moved_text.split("\n")) if a.strip() and b not in eset)
    if missing:
        problems.append(f"(a) {missing} original line(s) are not in the evidence file")
    if evidence != f"# Evidence: {title}\n\n[Back to the reader page]({base})\n\n" + moved_text:
        problems.append("(a) the evidence file is not its two first lines plus the original, byte for byte")
    if evidence.count("\n") != original.count("\n") + 4 or \
            index_page.record_text(evidence) != index_page.record_text(original):
        problems.append("(a) the evidence file is not the original plus four lines, link repoints aside")
    if moved:
        notes.append(f"{moved} line(s) with a link repointed to an evidence file")

    # (b) links into the evidence file
    seen = {}
    anchors = {ssp.gh_slug(t, seen) for _, _, t in ssp.headings_of(evidence.split("\n"))}
    n_links = 0
    for _, target in LINK.findall(reader):
        file, _, frag = target.partition("#")
        if file != ename:
            continue
        n_links += 1
        if frag and frag not in anchors:
            problems.append(f"(b) no heading in the evidence file for #{frag[:70]}")
    if not n_links:
        problems.append("(b) the reader page has no evidence link")

    # (c) shape
    if rlines[0] != f"# {title}" or len(title) > 90:
        problems.append(f"(c) title is not the short title cut from the original: {rlines[0][:80]}")
    verdicts = [x for x in rlines if x.startswith("## verdict:")]
    if len(verdicts) != 1 or verdicts[0][len("## verdict: "):] not in ssp.CLASS_TOKENS:
        problems.append("(c) the verdict heading is not the class token alone")
    if rlines[2:3] != verdicts:
        problems.append("(c) the verdict heading is not directly under the title")
    for n, line in enumerate(rlines, 1):
        if line.lstrip().startswith("|"):
            problems.append(f"(c) line {n}: table row")
        if line.startswith("#") and len(line.lstrip("# ")) > 120:
            problems.append(f"(c) line {n}: heading of {len(line)} characters")
        if len(ssp.rendered(line)) > 400:
            problems.append(f"(c) line {n}: {len(ssp.rendered(line))} characters as rendered")
        if line.startswith("## exposure"):
            problems.append(f"(c) line {n}: a machine-read exposure line belongs in the evidence file only")

    # (f) the index, first: (e) needs the findings
    want = {k: (ref_index.get(k) or {}).get(path) for k in ("verdicts", "verdictClass", "exposure", "findings", "checked")}
    got_verdict = index_page.verdict_of(path)
    got = {"verdicts": got_verdict, "verdictClass": index_page.classify(got_verdict) if got_verdict else None,
           "exposure": index_page.exposure_of(path)[0], "findings": index_page.findings_of(path) or None,
           "checked": index_page.checked_of(path)}
    if want["verdicts"] is None:
        notes.append("a new page, not in index.json at the ref: its index entries are not compared")
        want = dict(got)
    for k in want:
        if json.dumps(want[k]) != json.dumps(got[k]):
            problems.append(f"(f) index.json {k}[page] would change: {str(want[k])[:60]!r} -> {str(got[k])[:60]!r}")
    if got_verdict and want["verdictClass"] and verdicts and \
            index_page.classify(verdicts[0][len("## verdict: "):]) != want["verdictClass"]:
        problems.append("(f) the reader page's class token is not the indexed class")
    findings = want["findings"] or []
    by_anchor = {f["anchor"]: f for f in findings}
    targets = re.findall(r'<a id="([^"]*)"></a>', reader)
    for a in by_anchor:
        if targets.count(a) != 1:
            problems.append(f"(f) anchor has {targets.count(a)} targets on the reader page: #{a[:70]}")
    for a in targets:
        if a not in by_anchor:
            problems.append(f"(f) a target on the reader page is no finding anchor in index.json: #{a[:70]}")
    seen = {}
    own = {ssp.gh_slug(m.group(1), seen) for m in (re.match(r"^#{1,6} +(.*?)\s*$", x) for x in rlines) if m}
    for a in own & set(by_anchor):
        problems.append(f"(f) a reader heading's own anchor is a finding anchor: #{a[:70]}")
    import prep_drift
    m = re.search(r"reviewed (\d{4}-\d{2}-\d{2})", original)     # what page_date read from the original
    if prep_drift.page_date(path) != (m.group(1) if m else ""):
        problems.append("(f) tools/prep_drift.py page_date reads another review date than from the original")

    # (e) wording
    hay = server_norm(original)
    heads = [t for _, _, t in ssp.headings_of(olines)]
    head_titles = [title_norm(t) for t in heads]
    rows = dict(ssp.identity_rows(ssp.Page(path, original)))
    counts = ", ".join(f"{n} {s}" for s in index_page.SEVERITIES
                       for n in [sum(f["severity"] == s.lower() for f in findings)] if n)

    def bad(n, line, why):
        problems.append(f"(e) line {n}: {why}: {line[:90]}")

    def found(text):
        text = uncut(text)
        return not text or server_norm(text) in hay

    def entry_ok(anchor, sev, state, short):
        """The short entry behind a target is cut from the finding that owns the anchor."""
        f = by_anchor.get(anchor)
        if not f or f["severity"] != sev.lower() or (f["deployed"] or "") != state.lower():
            return False
        return title_norm(f["title"]).startswith(server_norm(uncut(short).replace("\\", "")))

    pending, section = None, None
    for n, raw in enumerate(rlines, 1):
        s = raw.strip()
        if not s:
            continue
        m = re.fullmatch(r'<a id="([^"]*)"></a>', s)
        if m:
            pending = m.group(1)
            continue
        if s.startswith("#"):
            level, text = re.match(r"^(#+) (.*)$", s).groups()
            if level == "#":
                ok = text == title
            elif level == "##":
                ok = text.startswith("verdict: ") or text in ("Facts", "Findings", "Addenda", "Withdrawn", "Evidence")
                section = text
            elif re.fullmatch(r"(INFO|MEDIUM|LOW) \(\d+\)", text):
                ok = text == f"{text.split()[0]} ({sum(f['severity'] == text.split()[0].lower() for f in findings)})"
            else:
                m = re.fullmatch(r"(CRITICAL|HIGH|MEDIUM|LOW)(?: · (ON|OFF|ARMED))? · (.*)", text)
                ok = bool(m) and pending is not None and entry_ok(pending, m.group(1), m.group(2) or "", m.group(3))
                pending = None
            if not ok:
                bad(n, s, "heading is not structural and not cut from the finding its target names")
            continue
        if s == f"Details are in the [evidence file]({ename}).":
            if findings:
                bad(n, s, "the page has finding headings")
            continue
        if s.startswith("Finding headings in the evidence file: "):
            if s != f"Finding headings in the evidence file: {counts}.":
                bad(n, s, "the counts are not those of the indexed findings")
            continue
        m = re.fullmatch(r'- <a id="([^"]*)"></a>\[(MEDIUM|LOW)(?: · (ON|OFF|ARMED))? · (.*)\]\(([^)\s]*)\)', s)
        if m:
            if len(findings) <= ssp.COMPACT_OVER or not entry_ok(m.group(1), m.group(2), m.group(3) or "", m.group(4)):
                bad(n, s, "list entry is not cut from the finding its target names")
            continue
        m = re.fullmatch(r'- <a id="([^"]*)"></a>\[(.*)\]\(([^)\s]*)\)(?: · (ON|OFF|ARMED))?', s)
        if m:
            if not entry_ok(m.group(1), "INFO", m.group(4) or "", m.group(2)):
                bad(n, s, "list entry is not cut from the finding its target names")
            continue
        m = re.fullmatch(r"(?:- )?\[([^\]]*)\]\(([^)\s]*)\)", s)
        if m and m.group(2).partition("#")[0] == ename:
            text = server_norm(uncut(m.group(1)).replace("\\", ""))
            if not (m.group(1) in ("Evidence", "Full evidence") or any(h.startswith(text) for h in head_titles)):
                bad(n, s, "link text is not the start of a heading of the original")
            continue
        item = re.sub(r"^- ", "", s)
        m = re.match(r"^\*\*([^*]+)\*\*\s*(.*)$", item) if raw.startswith("- **") else None
        if m:
            label, value = m.groups()
            if label in ("Exposure:", "Exposure services:", "Exposure scope:"):
                ok = found(value)
            elif section == "Facts" and label[:-1] in rows:
                h = re.fullmatch(r"([0-9a-f]{12}) \(in full: `((?:sha256:)?([0-9a-f]{64}))`\)", value)
                ok = (h.group(3).startswith(h.group(1)) and h.group(2) in rows[label[:-1]]) if h else \
                    server_norm(rows[label[:-1]]).startswith(server_norm(uncut(value)))
            else:
                ok = False
            if not ok:
                bad(n, s, "label or its text is not from the original")
            continue
        if not found(item):
            bad(n, s, "text is not in the original")

    sizes = [(text.count("\n"), len(text.encode())) for text in (original, reader, evidence)]
    return problems, [x for x in notes if x], sizes


def check_server_links():
    """Every link in the repository to an anchor inside a split server page or its evidence file.

    On the reader page the anchor must be a target it carries (a finding anchor) or one of its own
    headings; in the evidence file it must be a heading there."""
    cache, bad, n = {}, [], 0
    for root, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in files:
            if not name.endswith(".md"):
                continue
            src = os.path.relpath(os.path.join(root, name), REPO_ROOT)
            text = open(os.path.join(root, name)).read()
            for target, frag in re.findall(r"\]\(([^)\s#]+\.md)?#([^)\s]+)\)", text):
                if target.startswith("http"):
                    continue
                full = ssp.link_target(src, target) if target else src
                page = full[:-len(index_page.EVIDENCE_SUFFIX)] + ".md" if full.endswith(index_page.EVIDENCE_SUFFIX) else full
                if not ssp.is_server_page(page) or index_page.record_of(page) == page:
                    continue
                if not target and not src.endswith(index_page.EVIDENCE_SUFFIX):
                    continue                         # a reader page has no link to itself
                n += 1
                if full not in cache:
                    try:
                        body, seen = open(os.path.join(REPO_ROOT, full)).read(), {}
                    except FileNotFoundError:
                        bad.append(f"{src[-48:]}: no such file {target[-40:]}")
                        continue
                    cache[full] = set(re.findall(r'<a id="([^"]*)"></a>', body)) | {
                        ssp.gh_slug(t, seen) for _, _, t in ssp.headings_of(body.split("\n"))}
                if frag not in cache[full]:
                    bad.append(f"{src[-48:]}: {target[-40:]}#{frag[:60]}")
    return n, bad


def server_main(targets, ref):
    ref_index = json.loads(git_show(ref, "index.json"))
    failed = 0
    print(f"{'page':<34} {'original':>13} {'reader':>12} {'evidence':>13}  result   (lines/bytes)")
    for path in targets:
        problems, notes, sizes = check_server_page(path, ref, ref_index)
        cols = [f"{a}/{b}" for a, b in sizes] if sizes else ["-", "-", "-"]
        short = re.sub(r"^(?:.*/)?([^/]+)/(?:sha256|tag)-([0-9a-f]{8}).*$", r"\1 \2", path)
        if problems or len(targets) <= 20:
            print(f"{short[-34:]:<34} {cols[0]:>13} {cols[1]:>12} {cols[2]:>13}  {'FAIL' if problems else 'ok'}")
        for x in notes if problems or len(targets) <= 20 else []:
            print(f"    note: {x}")
        for x in problems[:12]:
            print(f"    FAIL {x}")
        if len(problems) > 12:
            print(f"    … and {len(problems) - 12} more")
        failed += bool(problems)
    n, bad = check_server_links()
    print(f"repository links with an anchor into split server pages and their evidence files: {n}, unresolved: {len(bad)}")
    for x in bad:
        print(f"    FAIL (b) {x}")
    print(f"{len(targets) - failed} of {len(targets)} server pages pass")
    return failed + bool(bad)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pages", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--server", action="store_true", help="every split server page under images/, manifests/, os/")
    ap.add_argument("--pilot", action="store_true", help="the twelve server pages of the 2026-12-09 pilot")
    ap.add_argument("--ref", default="origin/main")
    args = ap.parse_args()
    server = [p for p in index_page.page_files() if index_page.record_of(p) != p] if args.server or args.all else \
        list(ssp.PILOT) if args.pilot else [p for p in args.pages if ssp.is_server_page(p)]
    args.pages = [p for p in args.pages if p not in server]
    server_failed = server_main(server, args.ref) if server else 0
    if server and not (args.pages or args.all):
        sys.exit(1 if server_failed else 0)
    all_pages = list_pages(args.ref)
    targets = all_pages if args.all else args.pages
    if not targets:
        ap.error("name a page or pass --all")
    anchors = {}
    for p in all_pages:
        e = os.path.join(REPO_ROOT, p[:-3] + ".evidence.md")
        if os.path.exists(e):
            anchors[os.path.normpath(p[:-3] + ".evidence.md")] = anchors_of(open(e).read())
    failed = 0
    print(f"{'page':<46} {'original':>15} {'reader':>13} {'evidence':>15}  result   (lines/bytes)")
    for path in targets:
        problems, notes, sizes = check_page(path, args.ref, all_pages, anchors)
        cols = [f"{a}/{b}" for a, b in sizes] if sizes else ["-", "-", "-"]
        print(f"{path.replace('client/teemoon-', ''):<46} {cols[0]:>15} {cols[1]:>13} {cols[2]:>15}  "
              f"{'FAIL' if problems else 'ok'}")
        for x in notes:
            print(f"    note: {x}")
        for x in problems[:12]:
            print(f"    FAIL {x}")
        if len(problems) > 12:
            print(f"    … and {len(problems) - 12} more")
        failed += bool(problems)
    if args.all:
        n, bad = check_repository_links(all_pages)
        print(f"repository links into client release pages with an anchor: {n}, unresolved: {len(bad)}")
        for x in bad:
            print(f"    FAIL (b) {x}")
        failed += bool(bad)
    print(f"{len(targets) - min(failed, len(targets))} of {len(targets)} pages pass" if not args.all or not failed
          else f"FAILED: {failed} problem group(s)")
    sys.exit(1 if failed or server_failed else 0)


if __name__ == "__main__":
    main()
