#!/usr/bin/env python3
"""Split a client release page into a short reader page and an evidence file.

    python3 tools/split_page.py --all
    python3 tools/split_page.py client/teemoon-ios/v1.1.1-fbadfad.md

The ORIGINAL page is always read from git (default ref: origin/main), so a
re-run gives the same two files however often it is run. Where the page is
already split at that ref, the original is its evidence file without the two
lines the split added. A page that the ref does not hold yet (a new release
on a work branch) is read the same way from HEAD. `--from-evidence` reads the evidence file in the
working tree instead, to rebuild a reader page after the record was edited
(an addendum, say):

    <page>.md            the reader page (same path, same URL)
    <page>.evidence.md   "# Evidence: <title>", a link back, then the original
                         page, complete and in its original order

The converter is not a reviewer. It moves text; it writes none. Every
sentence on the reader page is cut from the original page. The only words it
adds are section headings, labels, the facts list, and finding titles cut
down from the original headings. `tools/check_split.py` proves this per page.

Two kinds of page:

  plain   the page has "## Summary" and "## What was found, in plain terms"
          (1.1.0 and later). The reader page is built from those sections.
  record  the page has no plain-terms section (1.0.0 to 1.0.6). The reader
          page gives the verdict, the facts list and the finding titles with
          their evidence links, and says "Details are in the evidence file."

A plain page from 1.2.0 on opens its plain-terms section with
"### Keys and messages" and groups its technical findings under "####"
headings (CORE, EDGE, OUTSIDE), each defined in the opening sentence of
"### Findings" as `NAME (what it asks)`. For such a page "## Keys and
messages" is that subsection, word for word, then the "### Is my data
safe?" paragraph; each open finding is placed by
the group its finding heading stands under: "## Open issues" for every group
but OUTSIDE, "## Other checks" for OUTSIDE, ahead of the minor notes. The
line above each group is the record's own definition of it.

A published record is corrected only by dated addenda. Where the evidence
file in the working tree is the record at the ref plus such a correction
(`accepted_changes`: text appended under "## Addendum YYYY-MM-DD — …"
headings, and a clause "; see the addendum of YYYY-MM-DD" appended to the
verdict line), that working-tree record is the original, so a re-run keeps
it. Any other difference stops the run. A file is written only when its
content changes.

A plain page whose verdict line carries that pointer clause gets the facts
line "Keys and messages: see the addendum of YYYY-MM-DD", linked to the
addendum's heading, in place of "nothing found", and under "## Keys and
messages" the line "See the addendum of YYYY-MM-DD.", linked the same way,
in place of the tool's own "Nothing found."; the record's sentences follow.

The one change made to the original text in the evidence file: a link from
one client page to an anchor in another (`](v1.0.2-21d534e.md#findings)`) is
pointed at that page's evidence file, where the anchor now lives.
"""
import argparse
import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_REF = "origin/main"
PAGE_DIRS = ("client/teemoon-ios", "client/teemoon-android")
PAGE_RE = re.compile(r"^(?:(tf)-|v)(\d+\.\d+\.\d+)(?:-(\d+))?-([0-9a-f]{7,})\.md$")
LIMIT = 380            # longest content run on one reader line
TITLE_AIM = 76
SEVERITY_WORD = {"CRITICAL": "Critical", "HIGH": "High", "MEDIUM": "Medium",
                 "LOW": "Low", "INFO": "Minor note"}
FINDING_RE = re.compile(r"^(CRITICAL|HIGH|MEDIUM|LOW|INFO|FIXED)\b")
TAG_RE = re.compile(r"^(?:gate|disk|display|egress|log|tests?|documentation|repository|ask|clipboard)"
                    r"(?:, (?:gate|disk|display|egress|log))?: ")
MORE_SECTIONS = ("How to check this yourself", "Residuals", "Not traced", "Controls that would change the verdict",
                 "Mutation checks", "Runtime", "Verdict")
LABELS = {"What can happen": "What can happen:", "When": "When:", "Does it affect you?": "Does it affect you?",
          "Planned fix": "Fix:"}

# A plain-terms heading that is too long for a phone, and the part of it that
# is kept as the title. Each value is a run of words from the heading itself.
TITLE_OVERRIDES = {
    "When Intel's service cannot be reached, the app's own hardware check can be passed without real hardware":
        "the app's own hardware check can be passed without real hardware",
    "Four lines say near.ai's gateway does not have the key, and the app does not check that":
        "Four lines say near.ai's gateway does not have the key",
    "Four lines say near.ai's gateway does not have the key; the app does not check that":
        "Four lines say near.ai's gateway does not have the key",
}
# A plain-terms item with no finding heading of its own: the evidence section
# that holds it, by page and by the start of the plain-terms heading.
EVIDENCE_OVERRIDES = {
    ("client/teemoon-ios/v1.1.1-fbadfad.md", "Fixed before release"): "Build 64 findings: status at this commit",
    ("client/teemoon-ios/v1.2.0-f9bf41e.md", "Fixed: smaller items from 1.1.1"): "Status of the 1.1.1 findings and addenda",
}
ADDENDUM_HEAD_RE = re.compile(r"^## Addendum (\d{4}-\d{2}-\d{2}) — \S")
POINTER_RE = re.compile(r"; see the addendum of (\d{4}-\d{2}-\d{2})\b")
KEYS_ITEM = "Keys and messages"     # the first plain-terms subsection from 1.2.0 on; never an issue
OUTSIDE_GROUP = "OUTSIDE"           # the finding group whose open findings go under "Other checks"


# ---------------------------------------------------------------- git, names

def git_show(ref, path):
    return subprocess.run(["git", "-C", REPO_ROOT, "show", f"{ref}:{path}"],
                          check=True, capture_output=True, text=True).stdout


def has(ref, path):
    return not subprocess.run(["git", "-C", REPO_ROOT, "cat-file", "-e", f"{ref}:{path}"], capture_output=True).returncode


def source_ref(ref, path):
    """`ref`, or HEAD for a page that `ref` does not hold yet (a new release on a work branch)."""
    return ref if has(ref, path) else "HEAD"


def list_pages(ref):
    """Release pages under the two client folders at `ref`, and those only HEAD has yet (never evidence files)."""
    out = []
    for d in PAGE_DIRS:
        names = set()
        for r in (ref, "HEAD"):
            names |= set(subprocess.run(["git", "-C", REPO_ROOT, "ls-tree", "--name-only", f"{r}:{d}"],
                                        capture_output=True, text=True).stdout.split("\n"))
        out += [f"{d}/{n}" for n in sorted(names) if PAGE_RE.match(n)]
    return out


def original_text(ref, path, all_pages, from_evidence=False, published_only=False):
    """The full record of a page: the page as it was before the split.

    Before a page is split that is the page itself at `ref`. Once it has been
    split, the record is its evidence file (at `ref`, or in the working tree
    with --from-evidence) without the two first lines the split added.
    """
    epath = evidence_path(path)
    ref = source_ref(ref, path)
    if from_evidence:
        with open(os.path.join(REPO_ROOT, epath)) as f:
            text = f.read()
    elif not has(ref, epath):
        return git_show(ref, path)
    else:
        text = git_show(ref, epath)
        if not published_only and os.path.exists(os.path.join(REPO_ROOT, epath)):
            # The record in the working tree, where it is the published one plus dated addenda.
            published = record_of(epath, text, all_pages)
            with open(os.path.join(REPO_ROOT, epath)) as f:
                working = record_of(epath, f.read(), all_pages)
            if working != published:
                _, problems = accepted_changes(published, working)
                if problems:
                    sys.exit(f"{epath}: differs from {ref} by more than a dated addendum ({problems[0]}); "
                             "restore it, or pass --from-evidence")
                return working
            return published
    return record_of(epath, text, all_pages)


def record_of(epath, text, all_pages):
    """An evidence file's text as the record was written: without the two first lines and the link repoints."""
    m = re.match(r"^# Evidence: [^\n]*\n\n\[Back to the reader page\]\([^)\n]*\)\n\n", text)
    if not m:
        sys.exit(f"{epath}: does not start with the two evidence lines")
    names = "|".join(re.escape(os.path.basename(p)[:-3]) for p in all_pages)
    return re.sub(rf"\]\(((?:[^)\s#]*/)?)({names})\.evidence\.md#", r"](\1\2.md#", text[m.end():])


def verdict_line(text):
    m = re.search(r"^## verdict:.*$", text, re.M)
    return m.group(0) if m else ""


def verdict_pointer(text):
    """The date of the last "; see the addendum of YYYY-MM-DD" clause on the verdict line, or None."""
    dates = POINTER_RE.findall(verdict_line(text))
    return dates[-1] if dates else None


def accepted_changes(published, working):
    """How a record may differ from its published text: by dated addenda only.

    Returns (what was accepted, problems). Accepted: text appended after the published record's last
    line that begins with a "## Addendum YYYY-MM-DD — …" heading and has no other heading of level 1
    or 2; and a verdict line that is the published line plus a clause appended at its end beginning
    "; see the addendum of YYYY-MM-DD", the date being that of an addendum heading in the record.
    """
    accepted, problems = [], []
    pl, wl = published.split("\n"), working.split("\n")
    pv, wv = verdict_line(published), verdict_line(working)
    if pv and wv != pv:
        k = pl.index(pv)
        tokens = [re.match(r"^## verdict: ([A-Z][A-Z-]*)(?![\w-])", v) for v in (pv, wv)]
        m = POINTER_RE.match(wv[len(pv):]) if wv.startswith(pv) else None
        dates = {d for line in wl if re.match(r"^#{2,3} Addendum\b", line) for d in re.findall(r"\d{4}-\d{2}-\d{2}", line)}
        if wl[k:k + 1] != [wv]:
            problems.append("the verdict line is not where the published one is")
        elif not all(tokens) or tokens[0].group(1) != tokens[1].group(1):
            problems.append("the verdict line's class token is changed")
        elif not m:
            problems.append('the verdict line is not the published line plus a clause appended at its end '
                            'that begins "; see the addendum of YYYY-MM-DD"')
        elif m.group(1) not in dates:
            problems.append(f"the verdict line points to an addendum of {m.group(1)}; "
                            "the record has no addendum heading of that date")
        else:
            accepted.append(f"verdict pointer added (see the addendum of {m.group(1)})")
        if wl[k:k + 1] == [wv]:
            wl[k] = pv                               # the rest is compared with the verdict line set aside
            working = "\n".join(wl)
    if not working.startswith(published) or not published.endswith("\n"):
        n = next((k for k, (x, y) in enumerate(zip(pl, wl), 1) if x != y), min(len(pl), len(wl)))
        problems.append(f"the published text is changed at line {n} of the record")
        return accepted, problems
    tail = working[len(published):].strip("\n")
    if tail:
        lines, fence, heads = tail.split("\n"), False, []
        for line in lines:
            if line.lstrip().startswith("```"):
                fence = not fence
            elif not fence and re.match(r"^#{1,2} ", line):
                heads.append(line)
        other = [h for h in heads if not ADDENDUM_HEAD_RE.match(h)]
        if not ADDENDUM_HEAD_RE.match(lines[0]):
            problems.append(f'the appended text does not begin with a "## Addendum YYYY-MM-DD — …" heading: {lines[0][:50]}')
        elif other:
            problems.append(f"an appended heading is not an addendum heading: {other[0][:50]}")
        else:
            dates = ", ".join(ADDENDUM_HEAD_RE.match(h).group(1) for h in heads)
            accepted.insert(0, f"addendum {dates} appended: {len(lines)} lines")
    return accepted, problems


def evidence_path(path):
    return path[:-3] + ".evidence.md"


def page_identity(path, all_pages):
    """Platform, version, build and the reader page's title, from the file name."""
    m = PAGE_RE.match(os.path.basename(path))
    tf, version, build, short = m.group(1), m.group(2), m.group(3), m.group(4)[:7]
    ios = "/teemoon-ios/" in path
    title = f"teemoon for {'iPhone' if ios else 'Android'} {version}"
    if tf:
        title += f" (TestFlight build {build})"
    elif not ios:
        same = [p for p in all_pages if os.path.dirname(p) == os.path.dirname(path)
                and PAGE_RE.match(os.path.basename(p)).group(2) == version]
        if len(same) > 1:
            title += f" ({build})"
    return {"ios": ios, "version": version, "build": build, "short": short, "title": title}


# ------------------------------------------------------------------ markdown

def gh_slug(heading, seen):
    """GitHub's anchor for a heading, with duplicate suffixing.

    The same rule as tools/index_page.py `slug`, except that an underscore
    inside a code span is kept, as GitHub keeps it (`report_data`).
    """
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    parts = re.split(r"(`[^`]*`)", t)
    t = "".join(p[1:-1] if p.startswith("`") and p.endswith("`") and len(p) > 1 else re.sub(r"[*_]", "", p)
                for p in parts).lower()
    t = re.sub(r"[^\w\- ]", "", t).replace(" ", "-")
    n = seen.get(t, 0)
    seen[t] = n + 1
    return t if n == 0 else f"{t}-{n}"


def headings_of(lines):
    """[(line index, level, text)] for ATX headings outside code fences."""
    out, fence = [], False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        m = None if fence else re.match(r"^(#{1,6}) +(.*?)\s*$", line)
        if m:
            out.append((i, len(m.group(1)), m.group(2)))
    return out


def paragraphs(lines):
    """Blank-line separated blocks, each joined to one line; tables and lists stay line by line."""
    out, cur = [], []
    for line in lines + [""]:
        s = line.strip()
        if not s:
            if cur:
                out.append(cur)
            cur = []
        else:
            cur.append(s)
    blocks = []
    for b in out:
        if b[0].startswith("|"):
            blocks.append(("table", b))
        elif re.match(r"^(- |\d+\. )", b[0]):
            items = []
            for s in b:
                if re.match(r"^(- |\d+\. )", s):
                    items.append(re.sub(r"^(- |\d+\. )", "", s))
                else:
                    items[-1] += " " + s
            blocks.append(("list", items))
        else:
            blocks.append(("para", " ".join(b)))
    return blocks


def split_top(text, sep="; "):
    """Split at `sep` outside parentheses; the separator's punctuation stays on the left piece."""
    out, depth, start, i = [], 0, 0, 0
    while i < len(text):
        c = text[i]
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(0, depth - 1)
        elif depth == 0 and text.startswith(sep, i):
            out.append(text[start:i + len(sep) - 1])
            start = i + len(sep)
            i = start
            continue
        i += 1
    out.append(text[start:])
    return out


def _pack(pieces, limit):
    out, cur = [], ""
    for p in pieces:
        if cur and len(cur) + 1 + len(p) > limit:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}" if cur else p
    if cur:
        out.append(cur)
    return out


def chunks(text, limit=LIMIT):
    """`text` cut into runs of at most `limit` characters, at sentence ends where possible.

    Only whitespace is removed, so every run is found word for word in the text.
    """
    text = text.strip()
    if len(text) <= limit:
        return [text]
    out = []
    for sentence in re.split(r"(?<=[.?!])\s+(?=[A-Z\"“(\[*`])", text):
        if len(sentence) <= limit:
            out.append(sentence)
            continue
        # A long sentence: at semicolons outside brackets first, then at commas, then between words.
        clauses = []
        for clause in split_top(sentence):
            if len(clause) > limit:
                parts = re.split(r"(?<=[,;])\s+", clause)
                clause = _pack(parts if max(map(len, parts)) <= limit else clause.split(" "), limit)
            clauses += clause if isinstance(clause, list) else [clause]
        out += _pack(clauses, limit)
    return _pack(out, 300) if all(len(o) <= 300 for o in out) else out


def labelled(label, text, indent=""):
    """`- **label** text`, or the label with the text in sub-items when it is long."""
    parts = chunks(text)
    if len(parts) == 1:
        return [f"{indent}- **{label}** {parts[0]}"]
    return [f"{indent}- **{label}**"] + [f"{indent}  - {p}" for p in parts]


def cap(text):
    """First letter upper-case; a name that is written lower-case (near.ai) or code stays as it is."""
    return text if re.match(r"near\.ai|teemoon|`", text) else text[:1].upper() + text[1:]


def cut_title(text):
    """A finding title of about 70 characters, cut from the start of `text` ("…" marks a cut)."""
    return cap(_cut_title(text))


def _cut_title(text):
    text = TAG_RE.sub("", text.strip())
    if text in TITLE_OVERRIDES:
        return TITLE_OVERRIDES[text]
    if len(text) <= TITLE_AIM:
        return text
    first = split_top(text)[0].rstrip(";")
    if 20 <= len(first) <= TITLE_AIM:
        return first + " …"
    words, cur = first.split(" "), ""
    for w in words:
        if len(cur) + 1 + len(w) > TITLE_AIM - 2:
            break
        cur = f"{cur} {w}" if cur else w
    return cur.rstrip(",:") + " …"


# ------------------------------------------------------------- page analysis

class Page:
    def __init__(self, path, text, all_pages):
        self.path, self.text = path, text
        self.lines = text.split("\n")
        self.ident = page_identity(path, all_pages)
        self.evidence_name = os.path.basename(evidence_path(path))
        self.heads = headings_of(self.lines)
        # Anchors as they are in the evidence file: its new first heading comes first.
        seen = {}
        gh_slug("Evidence: " + self.ident["title"], seen)
        self.anchor = {i: gh_slug(t, seen) for i, _, t in self.heads}

    def link(self, line_index):
        return f"{self.evidence_name}#{self.anchor[line_index]}"

    def section(self, pos):
        """Body lines of heading number `pos`, up to the next heading of the same or a higher level."""
        i, level, _ = self.heads[pos]
        end = len(self.lines)
        for j, l2, _ in self.heads[pos + 1:]:
            if l2 <= level:
                end = j
                break
        return self.lines[i + 1:end], end

    def find(self, prefix, level=None):
        for pos, (i, l, t) in enumerate(self.heads):
            if t.startswith(prefix) and (level is None or l == level):
                return pos
        return None


def split_finding(text):
    """('MEDIUM (deployed: ON; …)', 'gate: an enclave …') from a finding heading."""
    depth = 0
    for i, c in enumerate(text):
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif depth == 0 and text.startswith(" — ", i):
            return text[:i], text[i + 3:]
    return text, ""


def analyse_findings(page):
    """Finding headings and addenda, in page order."""
    addenda, findings = [], []
    spans = []
    for pos, (i, level, t) in enumerate(page.heads):
        if t.startswith("Addendum"):
            body, end = page.section(pos)
            spans.append((i, end))
            date = re.search(r"\d{4}-\d{2}-\d{2}", t)
            line = re.sub(r"^Addendum\s*(—\s*)?", "", t)
            if date and line.startswith(date.group(0)):
                line = re.sub(r"^[\s:—]+", "", line[len(date.group(0)):])
            addenda.append({"index": i, "date": date.group(0) if date else None, "line": line,
                            "severities": [], "heads": [], "end": end})
    for i, level, t in page.heads:
        m = FINDING_RE.match(t)
        if not m:
            continue
        head, title = split_finding(t)
        sev = m.group(1)
        if sev == "FIXED":
            was = re.search(r"\((CRITICAL|HIGH|MEDIUM|LOW|INFO) at", head)
            sev, fixed = (was.group(1) if was else None), True
        else:
            fixed = bool(re.search(r"CLOSED at|fixed at this release|deployed: no\b", head))
        f = {"index": i, "severity": sev, "fixed": fixed, "head": head, "title": title, "text": t}
        owner = next((a for a in addenda if a["index"] < i < a["end"]), None)
        if owner:
            owner["severities"].append(sev)
            owner["heads"].append(f)
        else:
            findings.append(f)
    # A finding written as a bold paragraph inside an addendum has no heading; its severity still counts.
    for a in addenda:
        for line in page.lines[a["index"] + 1:a["end"]]:
            m = re.match(r"^\*\*(CRITICAL|HIGH|MEDIUM|LOW|INFO) \(", line)
            if m:
                a["severities"].append(m.group(1))
    # An addendum written as a bold paragraph (the carried-tag pages).
    for i, line in enumerate(page.lines):
        m = re.match(r"^\*\*Addendum (\d{4}-\d{2}-\d{2})\.\*\* (.*)$", line)
        if m:
            owner = max((h for h in page.heads if h[0] < i), key=lambda h: h[0])
            addenda.append({"index": owner[0], "date": m.group(1), "line": None, "body": m.group(2),
                            "severities": [], "heads": [], "end": i})
    return findings, addenda


def count_words(severities):
    order = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    return ", ".join(f"{severities.count(s)} {s.lower()}" for s in order if severities.count(s))


def full_commit(page):
    m = re.search(r"\(([0-9a-f]{40})\)", page.lines[0]) or re.search(r"commit `([0-9a-f]{40})`", page.text)
    return m.group(1) if m else None


def build_number(page):
    if page.ident["build"]:
        return page.ident["build"]
    v = page.ident["version"]
    alt = v[:-2] if v.endswith(".0") else v
    m = re.search(rf"(?:{re.escape(v)}|\b{re.escape(alt)}) \((\d+)\)", "\n".join(page.lines[:16]))
    return m.group(1) if m else None


def review_lines(page):
    """The identity table's review row and each stand-alone `reviewed …` line, word for word."""
    out = []
    for line in page.lines:
        m = re.match(r"^\| \*\*review\*\* \| (.*) \|\s*$", line)
        if m:
            out += [f"- {c}" for c in chunks(m.group(1))]
            break
    out2 = [line for line in page.lines if line.startswith("reviewed ")]
    return out, out2


# ------------------------------------------------------------------ building

def verdict_block(page):
    m = re.search(r"^## verdict: ([A-Z][A-Z-]*)\s*(.*)$", page.text, re.M)
    token, rest = m.group(1), re.sub(r"^—\s*", "", m.group(2).strip())
    out = [f"## verdict: {token}", ""]
    if len(rest) <= LIMIT:
        out.append(rest)
    else:
        for piece in split_top(rest):
            parts = chunks(piece)
            out.append(f"- {parts[0]}")
            out += [f"  - {c}" for c in parts[1:]]
    return out + [""]


def common_facts(page, addenda):
    out = []
    raised = [s for a in addenda for s in a["severities"] if s]
    if count_words(raised):
        out.append(f"- **Raised in dated addenda:** {count_words(raised)}")
    sha = full_commit(page)
    out.append(f"- **Commit:** {page.ident['short']}" + (f" (in full: commit `{sha}`)" if sha else ""))
    build = build_number(page)
    if build:
        out.append(f"- **Build:** {build}")
    return out


def addenda_block(page, addenda):
    if not addenda:
        return []
    out = ["## Addenda", ""]
    for a in addenda:
        sevs = [s for s in a["severities"] if s]
        sev = SEVERITY_WORD[sevs[0]] if len(sevs) == 1 else count_words(sevs)
        label = " · ".join(x for x in (a["date"], sev) if x) or "Addendum"
        if a["line"] is None:
            out += labelled(label + ":", a["body"])
        else:
            out.append(f"- **{label}:** {a['line']}")
        for f in a["heads"]:
            out += labelled("Status as recorded:", f["head"], "  ")
        target = a["heads"][0]["index"] if len(a["heads"]) == 1 else a["index"]
        out.append(f"  - [Evidence]({page.link(target)})")
    return out + [""]


def closing_block(page):
    out = ["## Evidence and review", "", f"- [Full evidence]({page.evidence_name})"]
    for i, level, t in page.heads:
        if level in (2, 3) and t.startswith(MORE_SECTIONS) and not t.startswith("Verdict as"):
            out.append(f"- [{cut_title(t)}]({page.link(i)})")
    row, alone = review_lines(page)
    out += [""] + row
    for line in alone:
        out += ["", line]
    return out


def finding_entry(page, f, heading=True):
    word = SEVERITY_WORD.get(f["severity"], "Fixed") if f["severity"] else "Fixed"
    title = cut_title(f["title"] or f["text"])
    if heading:
        out = [f"### {word}: {title}", ""]
        out += labelled("Status as recorded:", f["head"])
        out += [f"- [Evidence]({page.link(f['index'])})", ""]
    else:
        out = [f"- **{word}:** {title}"]
        out += labelled("Status as recorded:", f["head"], "  ")
        out += [f"  - [Evidence]({page.link(f['index'])})"]
    return out


def build_record(page, findings, addenda):
    """A page with no plain-terms section: verdict, facts, titles and links only."""
    open_ = [f for f in findings if not f["fixed"] and f["severity"] != "INFO"]
    notes = [f for f in findings if not f["fixed"] and f["severity"] == "INFO"]
    fixed = [f for f in findings if f["fixed"]]
    sections = [(i, t) for i, l, t in page.heads if t == "Findings"]
    out = [f"# {page.ident['title']}", ""] + verdict_block(page)
    out.append("- **Keys and messages:** see the verdict above")
    if open_:
        out.append(f"- **Open issues:** {count_words([f['severity'] for f in open_])}")
    elif not findings and sections:
        out.append("- **Open issues:** see " + ", ".join(f"[Findings]({page.link(i)})" for i, _ in sections))
    if notes:
        out.append(f"- **Minor notes:** {len(notes)}")
    if fixed:
        out.append(f"- **Fixed:** {len(fixed)}")
    out += common_facts(page, addenda)
    nt = [(i, t) for i, l, t in page.heads if t.startswith("Not traced")]
    if nt:
        out.append("- **Not done:** see " + ", ".join(f"[{t}]({page.link(i)})" for i, t in nt))
    out += ["", f"Details are in the [evidence file]({page.evidence_name}).", ""]
    if open_:
        out += ["## Open issues", ""]
        for f in open_:
            out += finding_entry(page, f)
    if notes:
        out += ["## Other checks", ""]
        for f in notes:
            out += finding_entry(page, f, heading=False)
        out.append("")
    if fixed:
        out += ["## Fixed", ""]
        for f in fixed:
            out += finding_entry(page, f, heading=False)
        out.append("")
    return out + addenda_block(page, addenda) + closing_block(page)


def plain_items(page):
    """The ### subsections of "What was found, in plain terms"."""
    pos = page.find("What was found, in plain terms", 2)
    _, end = page.section(pos)
    items = []
    for p in range(pos + 1, len(page.heads)):
        i, level, t = page.heads[p]
        if i >= end:
            break
        if level != 3:
            continue
        body, _ = page.section(p)
        m = re.match(r"^(.*?)\s*\(([^()]*)\)$", t)
        name, status = (m.group(1), m.group(2)) if m else (t, "")
        sev = re.search(r"\b(high|medium|low) severity", status)
        blocks = paragraphs(body)
        kind = ("keys" if t == KEYS_ITEM and not items
                else "notes" if any(k == "table" for k, _ in blocks)
                else "fixed" if name.startswith("Fixed") else "open")
        items.append({"name": name, "status": status, "severity": sev.group(1).upper() if sev else None,
                      "kind": kind, "blocks": blocks, "heading": t})
    return items


def match_evidence(page, items, findings):
    """Each plain-terms item's finding heading. The page lists both in the same order."""
    ptr = 0
    infos = [f for f in findings if f["severity"] == "INFO" and not f["fixed"]]
    for it in items:
        it["target"] = None
        if it["kind"] in ("notes", "keys"):
            continue
        for key, heading in EVIDENCE_OVERRIDES.items():
            if key[0] == page.path and (it["name"].startswith(key[1]) or it["heading"] == key[1]):
                it["target"] = next(i for i, _, t in page.heads if t == heading)
        if it["target"] is not None or not it["severity"]:
            continue
        for k in range(ptr, len(findings)):
            f = findings[k]
            if f["severity"] == it["severity"] and f["fixed"] == (it["kind"] == "fixed"):
                it["target"], ptr = f["index"], k + 1
                break
    return infos


def finding_groups(page):
    """The record's own grouping of its findings (1.2.0 on): {finding heading line: (group, its definition)}.

    A group is a `####` heading among the finding headings under "### Findings". Its definition is cut
    from the section's opening text, where each group is written as `NAME (what it asks)`.
    """
    fpos = page.find("Findings", 3)
    if fpos is None:
        return {}
    start = page.heads[fpos][0]
    intro = " ".join(page.lines[start + 1:page.heads[fpos + 1][0]]) if fpos + 1 < len(page.heads) else ""
    out, group = {}, None
    for i, level, t in page.heads[fpos + 1:]:
        if level == 4:
            m = re.search(rf"\b{re.escape(t)} \(([^()]*)\)", intro)
            group = (t, m.group(1) if m else None)
        elif level <= 3 and not FINDING_RE.match(t):
            break
        elif group:
            out[i] = group
    return out


def labelled_list(items, indent=""):
    out = []
    for text in items:
        m = re.match(r"^\*\*(.+?)\.?\*\* (.*)$", text)
        if m:
            label = LABELS.get(m.group(1), m.group(1) + ":")
            out += labelled(label, m.group(2), indent)
        else:
            parts = chunks(text)
            out.append(f"{indent}- {parts[0]}")
            out += [f"{indent}  - {p}" for p in parts[1:]]
    return out


def cells(row):
    return [c.strip() for c in row.strip().strip("|").split("|")]


def build_plain(page, findings, addenda):
    summary = {}
    pos = page.find("Summary", 2)
    body, _ = page.section(pos)
    for kind, block in paragraphs(body):
        m = re.match(r"^\*\*(What was [a-z ]+)\.\*\* (.*)$", block) if kind == "para" else None
        if m:
            summary[m.group(1)] = m.group(2)
    safe = paragraphs(page.section(page.find("Is my data safe?", 3))[0])
    items = plain_items(page)
    infos = match_evidence(page, items, findings)
    open_ = [it for it in items if it["kind"] == "open"]
    fixed = [it for it in items if it["kind"] == "fixed"]
    notes = next((it for it in items if it["kind"] == "notes"), None)
    keys = next((it for it in items if it["kind"] == "keys"), None)
    groups = finding_groups(page) if keys else {}
    outside = [it for it in open_ if groups.get(it["target"], ("",))[0] == OUTSIDE_GROUP]
    rows = [cells(r) for r in notes["blocks"][[k for k, _ in notes["blocks"]].index("table")][1][2:]] if notes else []
    found_first = re.split(r"(?<=[.])\s+(?=[A-Z])", summary["What was found"])[0]
    nothing = bool(re.match(r"^No (API key and no message was found|way was found for the app to pass)", found_first))

    out = [f"# {page.ident['title']}", ""] + verdict_block(page)
    pointer = verdict_pointer(page.text)
    if pointer:
        # The verdict now points to a later addendum, so "nothing found" no longer stands by itself.
        target = [a["index"] for a in addenda if a["date"] == pointer and a["line"] is not None][-1]
        out.append(f"- **Keys and messages:** [see the addendum of {pointer}]({page.link(target)})")
    elif nothing:
        out.append("- **Keys and messages:** nothing found")
    out.append(f"- **Open issues:** {count_words([it['severity'] for it in open_]) or 'none listed'}")
    if rows:
        out.append(f"- **Minor notes:** {len(rows)}")
    out += common_facts(page, addenda)
    out += labelled("Not done:", summary["What was not checked"])
    out += ["", "## Keys and messages", ""]
    if pointer:                                     # in place of the tool's own "Nothing found."
        out += [f"[See the addendum of {pointer}]({page.link(target)}).", ""]
    if keys:
        for kind, block in keys["blocks"]:
            out += labelled_list(block) + [""] if kind == "list" else [x for c in chunks(block) for x in (c, "")]
        for kind, block in safe:                    # "Is my data safe?": whose review this is
            for c in chunks(block):
                out += [c, ""]
    else:
        if nothing and not pointer:
            out += ["Nothing found.", ""]
        out += [found_first, ""]
        for kind, block in safe:
            for c in chunks(block):
                out += [c, ""]

    def open_entries(its):
        shown = None
        for it in its:
            group = groups.get(it["target"])
            if group and group != shown and group[1]:
                out.extend([cap(group[1]), ""])      # the record's own words for this group of findings
            shown = group
            open_entry(it)

    def open_entry(it):
        word = SEVERITY_WORD.get(it["severity"], "Issue")
        name = re.sub(r"^The one to know about: ", "", it["name"])
        out.extend([f"### {word}: {cut_title(name)}", ""])
        if it["status"]:
            out.append(f"- **Severity and status:** {it['status']}")
        for kind, block in it["blocks"]:
            out.extend(labelled_list(block) if kind == "list" else [f"- {c}" for c in chunks(block)])
        if it["target"] is not None:
            out.append(f"- [Evidence]({page.link(it['target'])})")
        out.append("")

    out += ["## Open issues", ""]
    open_entries([it for it in open_ if it not in outside])

    if notes or outside:
        out += ["## Other checks", ""]
        open_entries(outside)
    if notes:
        if outside:
            out += ["### Minor notes", ""]
        blocks = notes["blocks"]
        t = [k for k, _ in blocks].index("table")
        for kind, block in blocks[:t]:
            out += chunks(block) + [""]
        header = cells(blocks[t][1][0])
        linked = len(infos) == len(rows)
        for n, row in enumerate(rows):
            assert len(row) == len(header), (page.path, row)
            first = chunks(row[1])
            pad = " " * (len(row[0]) + 2)
            out.append(f"{row[0]}. {first[0]}")
            out += [f"{pad}- {c}" for c in first[1:]]
            for name, cell in zip(header[2:], row[2:]):
                out += labelled(LABELS.get(name, name + ":"), cell, pad)
            if linked:
                out.append(f"{pad}- [Evidence]({page.link(infos[n]['index'])})")
        out.append("")
        if not linked:
            fpos = page.find("Findings", 3)
            out += [f"[Evidence]({page.link(page.heads[fpos][0])})", ""]
        tail = [b for k, b in blocks[t + 1:] if k == "para" and not b.startswith("Each item appears")]
    else:
        tail = []
    closed = [b for b in tail if re.search(r"\b(closed|fixed)\b", b)]
    for b in tail:
        if b not in closed:
            out += chunks(b) + [""]

    tech_fixed = [f for f in findings if f["fixed"]]
    if fixed or closed:
        since = {m for it in fixed for m in re.findall(r"\bin (\d+\.\d+(?:\.\d+)?)$", it["status"])}
        out += [f"## Fixed since {since.pop()}" if len(since) == 1 else "## Fixed", ""]
        for it in fixed:
            out.append(f"- {cap(re.sub(r'^Fixed: ', '', it['heading']))}")
            for kind, block in it["blocks"]:
                out += labelled_list(block, "  ") if kind == "list" else [f"  - {c}" for c in chunks(block)]
            if it["target"] is not None:
                out.append(f"  - [Evidence]({page.link(it['target'])})")
        used = {it["target"] for it in fixed}
        rest = [f for f in tech_fixed if f["index"] not in used]
        for b in closed:
            parts = chunks(b)
            out.append(f"- {parts[0]}")
            out += [f"  - {p}" for p in parts[1:]]
            if len(rest) == 1 and len(closed) == 1:
                out.append(f"  - [Evidence]({page.link(rest[0]['index'])})")
        out.append("")
    elif tech_fixed:
        out += ["## Fixed", ""]
        for f in tech_fixed:
            out += finding_entry(page, f, heading=False)
        out.append("")
    return out + addenda_block(page, addenda) + closing_block(page)


def repoint(text, pages):
    """Links from this page to an anchor in another client page go to that page's evidence file."""
    names = {os.path.basename(p) for p in pages}

    def sub(m):
        return f"]({m.group(1)}{m.group(2)[:-3]}.evidence.md#" if m.group(2) in names else m.group(0)
    return re.sub(r"\]\(((?:[^)\s#]*/)?)([^)\s#/]+\.md)#", sub, text)


def convert(path, ref, all_pages, from_evidence=False):
    text = original_text(ref, path, all_pages, from_evidence)
    page = Page(path, text, all_pages)
    findings, addenda = analyse_findings(page)
    plain = page.find("What was found, in plain terms", 2) is not None and page.find("Summary", 2) is not None
    reader = (build_plain if plain else build_record)(page, findings, addenda)
    reader = "\n".join(reader).rstrip("\n") + "\n"
    reader = re.sub(r"\n{3,}", "\n\n", reader)
    evidence = (f"# Evidence: {page.ident['title']}\n\n"
                f"[Back to the reader page]({os.path.basename(path)})\n\n" + repoint(text, all_pages))
    return reader, evidence, "plain" if plain else "record"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pages", nargs="*", help="page paths relative to the repository root")
    ap.add_argument("--all", action="store_true", help="every release page under the two client folders")
    ap.add_argument("--ref", default=DEFAULT_REF, help="git ref the original pages are read from")
    ap.add_argument("--from-evidence", action="store_true",
                    help="rebuild from the evidence file in the working tree (after the record was edited there)")
    args = ap.parse_args()
    all_pages = list_pages(args.ref)
    targets = all_pages if args.all else args.pages
    if not targets:
        ap.error("name a page or pass --all")
    for path in targets:
        if path not in all_pages:
            sys.exit(f"{path}: not a release page at {args.ref} or HEAD")
        reader, evidence, kind = convert(path, args.ref, all_pages, args.from_evidence)
        for p, body in ((path, reader), (evidence_path(path), evidence)):
            full = os.path.join(REPO_ROOT, p)
            if os.path.exists(full) and open(full).read() == body:
                continue                             # unchanged: not rewritten
            with open(full, "w") as f:
                f.write(body)
        print(f"{path}: {kind}; reader {reader.count(chr(10))} lines, evidence {evidence.count(chr(10))} lines")


if __name__ == "__main__":
    main()
