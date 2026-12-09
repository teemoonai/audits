#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Split a SERVER-side audit page into a short reader page and an evidence file.

    python3 tools/split_server_page.py images/docker.io/<repo>/sha256-<64 hex>.md
    python3 tools/split_server_page.py --all            # every audit page under images/, manifests/, os/
    python3 tools/split_server_page.py --from-evidence <page>

The sibling of tools/split_page.py (client release pages), for the pages under
images/, manifests/ and os/ that index.json gates:

    <page>.md            the reader page (same path, same URL)
    <page>.evidence.md   "# Evidence: <reader title>", a link back, then the
                         original page: complete, unchanged, in its own order

The ORIGINAL is always read from git (default ref: origin/main), so a re-run
gives the same two files. Where the page is already split at that ref, the
original is its evidence file without the two lines the split added.
`--from-evidence` reads the evidence file in the working tree instead, to
rebuild a reader page after the record was edited there (an addendum, say).

The one change made to the original text in the evidence file: a link from
one page to a section anchor in another page (`](sha256-….md#not-traced)`)
is pointed at that page's evidence file, where the section now lives. A link
to a finding anchor is left alone: the reader page carries that anchor.

On a page with more than twelve findings the MEDIUM and LOW findings are
compact list items, as the INFO findings always are. A finding's first
paragraph is shown under it only when it opens with a sentence, not with a
bare list of line numbers.

The converter is not a reviewer. It moves text; it writes none. On the reader
page every sentence is cut from the original page. The only words it adds are
section headings, labels, finding titles cut down from the original headings,
and counts of the finding headings. `tools/check_split.py` proves this per
page.

What the apps read is unchanged by a split. tools/index_page.py reads the
verdict line, the exposure lines and the finding headings from the evidence
file and keys them by the reader page's path, so index.json does not change.
The apps open `<reader page>#<anchor>` for a finding, where <anchor> is the
indexer's slug of the original long heading. The reader page therefore carries
`<a id="<anchor>"></a>` in front of each finding's short entry.
"""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from index_page import (EVIDENCE_HEAD_RE, EVIDENCE_SUFFIX, FINDING_RE, SEVERITIES,  # noqa: E402
                        evidence_of, findings_in, page_files)
from split_page import chunks, git_show, headings_of, split_top  # noqa: E402

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_REF = "origin/main"
PAGE_RES = (re.compile(r"^images/.+/(?:sha256-[0-9a-f]{64}|tag-[^/]+)\.md$"),
            re.compile(r"^manifests/.+/sha256-[0-9a-f]{64}\.md$"),
            re.compile(r"^os/sha256-[0-9a-f]{64}\.md$"))
CLASS_TOKENS = ("QUALIFIED PASS", "PRIVATE", "LEAKS", "COMPROMISABLE", "INCONCLUSIVE")
LIMIT = 380            # longest content run on one reader line
TITLE_AIM = 80         # a finding's short title
FACT_AIM = 220         # one identity-table cell on the facts list
LEAD_AIM = 300         # the sentences shown under a finding
COMPACT_OVER = 12      # more findings than this: MEDIUM and LOW become list items
# Rows of the identity table that go on the facts list, by their first cell
# (lower case, emphasis removed). Every other row stays in the evidence file.
FACT_KEYS = re.compile(
    r"^(?:image|images|manifest|file|tag|role|kind|named by"                    # what it is
    r"|digest|file_sha256|compose_hash|os_image_hash|[a-z_ ]*hash|[a-z_ ]*sha256"  # the digest or file hash
    r"|source|commit|identity|identity class|build attestation|file identity|base / source|resolved version"
    r"|seen in.*|runs on|ran on|status|serves|would serve|live|deployed|live-by-log service"
    r"|coverage|review)$")
HASH_KEYS = re.compile(r"^(?:digest|[a-z_ ]*hash|[a-z_ ]*sha256)$")
MORE_SECTIONS = ("Not traced", "Controls that would change the verdict", "Verdict", "Carried findings", "Residuals")

# The pilot of 2026-12-09: ten pages chosen to cover the kinds and eras, then
# one INCONCLUSIVE ungated page and one COMPROMISABLE page.
PILOT = (
    "images/docker.io/nearaidev/vllm-proxy-rs/sha256-9d2128e9c275ec6d672be49c8f2505aa9eaa4085840c9feacc0fff4f45c522ec.md",
    "images/docker.io/nearaidev/vllm/sha256-b8854fb1c5a9743267b074a1b2375b0478d4e4234c86ffc0271dcaf621f70280.md",
    "images/docker.io/nearaidev/vllm/sha256-f8e5480cd41f1ef4806ef232dbf49c777e422d12eb1eacd57b27ee20c3e7e9e8.md",
    "images/docker.io/nearaidev/sglang/sha256-2321e3c217f0757fe285187d28553183f051b8d1ceccb0deb6a7459c43ed3a45.md",
    "images/docker.io/otel/opentelemetry-collector-contrib/"
    "sha256-e40d61f10c9a617cca1ffd1be4d7e2b3a4b0f0001798ff07e58cabe82e618cea.md",
    "images/docker.io/nearaidev/vllm/sha256-1ed179af333e0bb2c5724858c7e68a6e268e0edd02ddb67f6105157287cd5c9a.md",
    "manifests/measured/sha256-32e60a8437f1b78d3e1624020dabe28282308e6bdcdc2b4f60da681357db10fc.md",
    "manifests/nearai/cvm-compose-files/prod/pack-small-models/"
    "sha256-3de1958fe517193c0b439a234faddc00ed3a1de96b0cefbd0925c5b9d368588b.md",
    "manifests/nearai/cvm-compose-files/prod/glm-5.3-flash-vllm-pd2x2/"
    "sha256-1c92e074af96b33f7dd7d12482c79700fd022d515f80860c1d6612c93e6b6e3d.md",
    "os/sha256-9b69bb1698bacbb6985409a2c272bcb892e09cdcea63d5399c6768b67d3ff677.md",
    "images/docker.io/levantolabs/sage2-hopper-pod/"
    "sha256-b5268f0a1bddf96895baf7b38f28cf814eaecc79d832d5660f4155584506009e.md",
    "images/docker.io/nearaidev/compose-manager-launcher/"
    "sha256-079a14b41deb11e0e27f9b69648e8b3d89bd6fb9ccf6071643b8f447fa415085.md",
)


# ------------------------------------------------------------------ the page

def is_server_page(path):
    return not path.endswith(EVIDENCE_SUFFIX) and any(r.match(path) for r in PAGE_RES)


def original_text(ref, path, from_evidence=False):
    """The full record of a page: the page as it was before the split."""
    epath = evidence_of(path)
    if from_evidence:
        with open(os.path.join(REPO_ROOT, epath)) as f:
            text = f.read()
    elif subprocess.run(["git", "-C", REPO_ROOT, "cat-file", "-e", f"{ref}:{epath}"], capture_output=True).returncode:
        if not subprocess.run(["git", "-C", REPO_ROOT, "cat-file", "-e", f"{ref}:{path}"], capture_output=True).returncode:
            return git_show(ref, path)
        # A new page, not at the ref yet: the record is in the working tree.
        if os.path.exists(os.path.join(REPO_ROOT, epath)):
            return original_text(ref, path, from_evidence=True)
        with open(os.path.join(REPO_ROOT, path)) as f:
            return f.read()
    else:
        text = git_show(ref, epath)
    m = EVIDENCE_HEAD_RE.match(text)
    if not m:
        sys.exit(f"{epath}: does not start with the two evidence lines")
    return text[m.end():]


_ANCHORS = {}


def anchors_of_page(path, ref):
    """(finding anchors the reader page carries, heading anchors of the evidence file) for a server page."""
    if path not in _ANCHORS:
        text = original_text(ref, path)
        lines = text.split("\n")
        head = "# Evidence: " + reader_title(lines[0][2:]) + "\n\n"
        seen = {}
        _ANCHORS[path] = ({f["anchor"] for f in findings_in(head + text)},
                          {gh_slug(t, seen) for _, _, t in headings_of((head + text).split("\n"))})
    return _ANCHORS[path]


def link_target(src, target):
    """The repository path a relative or root-relative link target names."""
    return os.path.normpath(target.lstrip("/") if target.startswith("/") else os.path.join(os.path.dirname(src), target))


def repoint(path, text, ref):
    """Links to a section anchor of a server page (this one or another) go to that page's evidence file.

    A finding anchor stays on the reader page, which carries it. An anchor that is neither is left
    as it is and reported by tools/check_split.py."""
    def sub(m):
        target, frag = m.group(1), m.group(2)
        full = link_target(path, target)
        if target.startswith("http") or not is_server_page(full) or \
                subprocess.run(["git", "-C", REPO_ROOT, "cat-file", "-e", f"{ref}:{full}"],
                               capture_output=True).returncode and not os.path.exists(os.path.join(REPO_ROOT, full)):
            return m.group(0)
        on_reader, in_evidence = anchors_of_page(full, ref)
        if frag in on_reader or frag not in in_evidence:
            return m.group(0)
        return f"]({target[:-3]}{EVIDENCE_SUFFIX}#{frag})"
    return re.sub(r"\]\(([^)\s#]+\.md)#([^)\s]+)\)", sub, text)


def reader_title(h1):
    """A short plain title cut from the original first heading.

    `docker.io/nearaidev/vllm-proxy-rs @ sha256:9d2128e9c275...` gives
    `nearaidev/vllm-proxy-rs 9d2128e9`: the registry host, the `@ sha256:` and
    everything after the first eight characters of the hash are dropped,
    the long parenthetical with them.
    """
    h1 = re.sub(r"[`*]", "", h1).strip()
    m = re.match(r"^(.*?)\s*@\s*(?:sha256:)?([0-9a-f]{7,8})[0-9a-f]*(?:\.\.\.|…)?", h1)
    if m:
        name, short = m.group(1), " " + m.group(2)
    else:
        name, short = h1, ""
    name = re.sub(r"^docker\.io/", "", name)
    name = re.sub(r"\s*\([^()]{41,}\)", "", name)            # a long parenthetical; a short one stays
    name = re.sub(r"\s*\([^()]*$", "", name) if len(name) > 70 else name
    return (name.strip() + short).strip()


def gh_slug(heading, seen):
    """GitHub's anchor for a heading, as nearly as it can be computed here.

    tools/index_page.py `slug` drops every underscore. GitHub keeps one that
    is text: inside a code span, inside a word (`web_context_search`), or with
    no partner to make emphasis with. Links into the evidence file use this
    rule; the anchors the apps use (index.json) are index_page's and get an
    explicit target on the reader page instead.
    """
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    out = []
    for part in re.split(r"(`[^`]*`)", t):
        if len(part) > 1 and part.startswith("`") and part.endswith("`"):
            out.append(part[1:-1])
            continue
        part = part.replace("*", "")
        # A run of underscores opens emphasis only where no letter or digit is before it, and closes it
        # only where none is after it; inside a word it is text. A run with no partner is text too.
        marks = [(m.start(), m.end(),
                  not re.match(r"[A-Za-z0-9]", part[m.start() - 1:m.start()] or " ") and
                  bool(re.match(r"\S", part[m.end():m.end() + 1] or " ")),
                  bool(re.match(r"\S", part[m.start() - 1:m.start()] or " ")) and
                  not re.match(r"[A-Za-z0-9]", part[m.end():m.end() + 1] or " "))
                 for m in re.finditer(r"_+", part)]
        drop, opener = set(), None
        for start, end, can_open, can_close in marks:
            if can_close and opener is not None:
                drop |= set(range(*opener)) | set(range(start, end))
                opener = None
            elif can_open:
                opener = (start, end)
        out.append("".join(c for i, c in enumerate(part) if i not in drop))
    t = "".join(out).lower()
    t = re.sub(r"[^\w\- ]", "", t).replace(" ", "-")
    n = seen.get(t, 0)
    seen[t] = n + 1
    return t if n == 0 else f"{t}-{n}"


# ----------------------------------------------------------- cutting, no writing

LINK = r"\[(?:[^\]\[]|\[[^\]]*\])*\]\([^)\s]*\)"
ATOM = re.compile(rf"{LINK}|`[^`\n]*`|\S")
ABBREVIATIONS = ("e.g.", "i.e.", "vs.", "cf.", "etc.", "approx.", "no.", "incl.")


def tokens(text):
    """Runs of non-blank text; a link or a code span is never broken, even with spaces inside."""
    out, cur, i = [], "", 0
    while i < len(text):
        if text[i].isspace():
            if cur:
                out.append(cur)
            cur = ""
            i += 1
            continue
        m = ATOM.match(text, i)
        cur += m.group(0)
        i = m.end()
    if cur:
        out.append(cur)
    return out


def rendered(text):
    """The text about as a reader sees it: link targets, emphasis marks and code marks removed."""
    text = unlink(text)
    return re.sub(r"\*\*|`|<a id=\"[^\"]*\"></a>", "", text)


def unlink(text):
    """Each link replaced by its own text. The words stay; the target is in the evidence file."""
    return re.sub(r"\[((?:[^\]\[]|\[[^\]]*\])*)\]\([^)\s]*\)", r"\1", text)


def ends_sentence(tok, nxt):
    r = rendered(tok)
    if tok.endswith("`") or r.lower() in ABBREVIATIONS or not re.search(r"[.?!][)\"”’]*$", r):
        return False
    return nxt is None or bool(re.match(r"[A-Z\"“(\[*`]", nxt))


def lead(text, limit, sentences=2):
    """The start of `text`, word for word: up to `sentences` sentences and about `limit` characters.

    A cut that is not at the end of a sentence ends in " …". Emphasis left
    open by the cut is closed, so nothing after it on the page turns bold.
    """
    toks = tokens(text)
    out, n, size, last_end = [], 0, 0, 0
    for i, tok in enumerate(toks):
        width = len(rendered(tok)) + 1
        if out and size + width > limit:
            break
        out.append(tok)
        size += width
        if ends_sentence(tok, toks[i + 1] if i + 1 < len(toks) else None):
            n += 1
            last_end = len(out)
            if n == sentences:
                break
    if len(out) == len(toks):
        return " ".join(out)
    cut = last_end != len(out)
    if cut and last_end and len(rendered(" ".join(out[:last_end]))) >= 60:
        out, cut = out[:last_end], False
    s = " ".join(out)
    if cut:
        s = s.rstrip(",;:—-").rstrip()
    if s.count("**") % 2:
        s += "**"
    if len(re.findall(r"(?<![*\\])\*(?!\*)", s)) % 2:
        s += "*"
    return s + (" …" if cut else "")


def citation_only(text):
    """True when the first sentence of `text` is a bare citation: line numbers, code spans, "Lines"."""
    toks = tokens(text)
    first = []
    for i, tok in enumerate(toks):
        first.append(tok)
        if ends_sentence(tok, toks[i + 1] if i + 1 < len(toks) else None):
            break
    words = re.sub(r"`[^`]*`", " ", " ".join(first))
    words = " ".join(w for w in words.split() if not re.search(r"\d", w))
    words = re.sub(r"\b(?:lines?|and|at|to|ll?|pp?)\b", " ", words, flags=re.I)
    return len(re.findall(r"[A-Za-z]", words)) < 12


def plain_title(text):
    """A heading's title with its code marks and emphasis marks removed, safe to put in a heading again."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[`*]", "", text).strip()
    text = re.sub(r"(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])", r"\\_", text)
    return re.sub(r"([<>\[\]])", r"\\\1", text)


def cut_title(text, aim=TITLE_AIM):
    """A short title cut from the start of `text`; " …" marks a cut."""
    text = " ".join(text.split())
    if len(text) <= aim:
        return text
    first = split_top(text)[0].rstrip(";")
    if 24 <= len(first) <= aim - 2:
        return first + " …"
    cur = ""
    for w in text.split(" "):
        if len(cur) + 1 + len(w) > aim - 2:
            break
        cur = f"{cur} {w}" if cur else w
    return cur.rstrip(",:;—-(").rstrip() + " …"


def labelled(label, text, indent=""):
    """`- **label** text`, or the label with the text in sub-items when it is long."""
    parts = chunks(" ".join(text.split()), LIMIT)
    if len(parts) == 1:
        return [f"{indent}- **{label}** {parts[0]}"]
    return [f"{indent}- **{label}**"] + [f"{indent}  - {p}" for p in parts]


# ------------------------------------------------------------- page analysis

class Page:
    def __init__(self, path, text):
        """`text` is the record as the evidence file holds it (links already repointed)."""
        self.path, self.text = path, text
        self.lines = text.split("\n")
        self.name = os.path.basename(path)
        self.evidence_name = os.path.basename(evidence_of(path))
        if not self.lines[0].startswith("# "):
            sys.exit(f"{path}: the first line is not the title")
        self.title = reader_title(self.lines[0][2:])
        self.heads = headings_of(self.lines)
        # Anchors as they are in the evidence file: its new first heading comes first.
        seen = {}
        gh_slug("Evidence: " + self.title, seen)
        self.anchor = {i: gh_slug(t, seen) for i, _, t in self.heads}
        self.evidence = (f"# Evidence: {self.title}\n\n[Back to the reader page]({self.name})\n\n" + text)

    def link(self, line_index):
        return f"{self.evidence_name}#{self.anchor[line_index]}"

    def body(self, pos):
        """Lines under heading number `pos`, up to the next heading of any level."""
        start = self.heads[pos][0] + 1
        end = self.heads[pos + 1][0] if pos + 1 < len(self.heads) else len(self.lines)
        return self.lines[start:end]


def first_paragraph(lines):
    """The first block under a heading when it is plain prose, joined to one line; else None."""
    block = []
    for line in lines:
        s = line.strip()
        if not s:
            if block:
                break
            continue
        block.append(s)
    if not block or re.match(r"^(\||```|>|[-*+] |\d+[.)] |<|#|---)", block[0]):
        return None
    return " ".join(block)


def analyse_findings(page):
    """The page's finding headings as the indexer reads them, each with its heading line and its lead."""
    entries = findings_in(page.evidence)
    heads = [(pos, i, t) for pos, (i, level, t) in enumerate(page.heads)
             if level == 3 and FINDING_RE.match("### " + t)]
    if len(entries) != len(heads):
        sys.exit(f"{page.path}: {len(entries)} findings by the indexer's rule, {len(heads)} finding headings here")
    out = []
    for entry, (pos, i, t) in zip(entries, heads):
        fm = FINDING_RE.match("### " + t)
        para = first_paragraph(page.body(pos))
        out.append({"severity": entry["severity"].upper(), "deployed": entry["deployed"],
                    "index_anchor": entry["anchor"], "index": i, "raw_title": fm.group(3),
                    "title": cut_title(plain_title(fm.group(3))),
                    "lead": lead(unlink(para), LEAD_AIM) if para and not citation_only(unlink(para)) else None})
    return out


def identity_rows(page):
    """(key, value) for each row of the table directly under the verdict, then the `**coverage:**` paragraph."""
    start = next(i for i, line in enumerate(page.lines) if line.startswith("## verdict:"))
    i, rows = start + 1, []
    while i < len(page.lines) and not page.lines[i].startswith("|"):
        if page.lines[i].startswith("#") and not page.lines[i].startswith("## exposure"):
            return rows
        i += 1
    while i < len(page.lines) and page.lines[i].startswith("|"):
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", page.lines[i].strip().strip("|"), maxsplit=1)]
        if len(cells) == 2 and cells[0] and not set(cells[0]) <= set("-: "):
            rows.append((re.sub(r"[`*]", "", cells[0]).strip(), cells[1]))
        i += 1
    while i < len(page.lines) and not page.lines[i].startswith(("#", "---")):
        m = re.match(r"^\*\*coverage:\*\*\s*(.+)$", page.lines[i].strip())
        if m:
            rows.append(("coverage", m.group(1)))
            break
        i += 1
    return rows


# ------------------------------------------------------------------ building

def verdict_block(page):
    m = re.search(r"^## verdict:\s*(.+)$", page.text, re.M)
    if not m:
        sys.exit(f"{page.path}: no '## verdict:' line")
    line = " ".join(m.group(1).split())
    token = next((t for t in CLASS_TOKENS if line.upper().startswith(t)), None)
    if not token:
        sys.exit(f"{page.path}: the verdict line opens with no class token")
    rest = re.sub(r"^[—–-]\s*", "", line[len(token):].strip())
    out = [f"## verdict: {token}", ""]
    if not rest:
        return out
    if len(rest) <= 400:
        out.append(rest)
    else:
        for piece in split_top(rest):
            parts = chunks(piece, LIMIT)
            out.append(f"- {parts[0]}")
            out += [f"  - {c}" for c in parts[1:]]
    return out + [""]


def exposure_block(page):
    out = []
    for key, label in (("exposure", "Exposure:"), ("exposure-services", "Exposure services:"),
                       ("exposure-scope", "Exposure scope:")):
        m = re.search(rf"^## {key}:\s*(.+)$", page.text, re.M)
        if m:
            out += labelled(label, m.group(1))
    return out + [""] if out else out


def facts_block(page):
    out = []
    for key, value in identity_rows(page):
        k = key.lower()
        if not FACT_KEYS.match(k):
            continue
        h = re.search(r"(sha256:)?([0-9a-f]{64})", value)
        if HASH_KEYS.match(k) and h:
            out.append(f"- **{key}:** {h.group(2)[:12]} (in full: `{h.group(0)}`)")
        else:
            value = re.sub(r"\]\(#([^)\s]+)\)", rf"]({page.evidence_name}#\1)", " ".join(value.split()))
            out.append(f"- **{key}:** {lead(value, FACT_AIM)}")
    return ["## Facts", ""] + out + [""] if out else []


def findings_block(page, findings):
    out = ["## Findings", ""]
    if not findings:
        return out + [f"Details are in the [evidence file]({page.evidence_name}).", ""]
    counts = [(s, sum(f["severity"] == s for f in findings)) for s in SEVERITIES]
    out += ["Finding headings in the evidence file: " + ", ".join(f"{n} {s}" for s, n in counts if n) + ".", ""]
    compact = ("INFO", "MEDIUM", "LOW") if len(findings) > COMPACT_OVER else ("INFO",)
    for sev in SEVERITIES:
        group = [f for f in findings if f["severity"] == sev]
        if sev in compact and group:
            out += [f"### {sev} ({len(group)})", ""]
            for f in group:
                state = f" · {f['deployed'].upper()}" if f["deployed"] else ""
                text = f"{f['title']}]({page.link(f['index'])}){state}" if sev == "INFO" else \
                    f"{sev}{state} · {f['title']}]({page.link(f['index'])})"
                out.append(f"- <a id=\"{f['index_anchor']}\"></a>[{text}")
            out.append("")
            continue
        for f in group:
            state = f" · {f['deployed'].upper()}" if f["deployed"] else ""
            out += [f"<a id=\"{f['index_anchor']}\"></a>", "", f"### {sev}{state} · {f['title']}", ""]
            if f["lead"]:
                out += [f["lead"], ""]
            out += [f"[Evidence]({page.link(f['index'])})", ""]
    return out


def addenda_block(page):
    heads = [(i, t) for i, level, t in page.heads if level == 2 and re.search(r"\baddendum\b", t, re.I)
             and not re.match(r"(?:verdict|exposure)[\w-]*:", t)]
    out = []
    if heads:
        out += ["## Addenda", ""] + [f"- [{cut_title(plain_title(t), 110)}]({page.link(i)})" for i, t in heads] + [""]
    heads = [(i, t) for i, level, t in page.heads if level in (2, 3) and t.startswith("WITHDRAWN")]
    if heads:
        out += ["## Withdrawn", ""] + [f"- [{cut_title(plain_title(t), 110)}]({page.link(i)})" for i, t in heads] + [""]
    return out


def closing_block(page):
    out = ["## Evidence", "", f"- [Full evidence]({page.evidence_name})"]
    done = set()
    for i, level, t in page.heads:
        prefix = next((p for p in MORE_SECTIONS if t.startswith(p)), None)
        if level in (2, 3) and prefix and prefix not in done:
            done.add(prefix)
            out.append(f"- [{prefix}]({page.link(i)})")     # the section's name only: its heading may say more
    return out


def convert(path, ref, from_evidence=False):
    page = Page(path, repoint(path, original_text(ref, path, from_evidence), ref))
    findings = analyse_findings(page)
    reader = ([f"# {page.title}", ""] + verdict_block(page) + exposure_block(page) + facts_block(page)
              + findings_block(page, findings) + addenda_block(page) + closing_block(page))
    reader = re.sub(r"\n{3,}", "\n\n", "\n".join(reader).rstrip("\n") + "\n")
    return reader, page.evidence, findings


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pages", nargs="*", help="page paths relative to the repository root")
    ap.add_argument("--all", action="store_true",
                    help="every audit page on disk under images/, manifests/ and os/ (the pages the indexer reads)")
    ap.add_argument("--pilot", action="store_true", help="the twelve pages of the 2026-12-09 pilot")
    ap.add_argument("--ref", default=DEFAULT_REF, help="git ref the original pages are read from")
    ap.add_argument("--from-evidence", action="store_true",
                    help="rebuild from the evidence file in the working tree (after the record was edited there)")
    args = ap.parse_args()
    targets = page_files() if args.all else list(PILOT) if args.pilot else args.pages
    if not targets:
        ap.error("name a page or pass --all")
    for path in targets:
        if not is_server_page(path):
            sys.exit(f"{path}: not a page under images/, manifests/ or os/")
        reader, evidence, findings = convert(path, args.ref, args.from_evidence)
        for p, body in ((path, reader), (evidence_of(path), evidence)):
            with open(os.path.join(REPO_ROOT, p), "w") as f:
                f.write(body)
        if not args.all:
            print(f"{path[:60]}…: {len(findings)} findings; reader {len(reader.encode())} bytes, "
                  f"evidence {len(evidence.encode())} bytes")
    if args.all:
        print(f"{len(targets)} pages split")


if __name__ == "__main__":
    main()
