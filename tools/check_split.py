#!/usr/bin/env python3
"""Check the reader page and evidence file that tools/split_page.py wrote.

    python3 tools/check_split.py --all
    python3 tools/check_split.py client/teemoon-ios/v1.1.1-fbadfad.md

Per page, against the ORIGINAL page read from git (default ref: origin/main;
where the page is already split at that ref, the original is its evidence
file there without the two lines the split added):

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

Exit status 1 if any page fails.
"""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from index_page import slug as index_slug  # noqa: E402

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE_DIRS = ("client/teemoon-ios", "client/teemoon-android")
PAGE_RE = re.compile(r"^(?:(tf)-|v)(\d+\.\d+\.\d+)(?:-(\d+))?-([0-9a-f]{7,})\.md$")
COUNTS = r"\d+ (?:critical|high|medium|low)(?:, \d+ (?:high|medium|low))*"
SEV = r"(?:Critical|High|Medium|Low|Minor note|Fixed|Issue)"
SECTION_HEADINGS = {"Keys and messages", "Open issues", "Other checks", "Fixed", "Addenda", "Evidence and review"}
FIXED_LABELS = {"What can happen:", "When:", "Does it affect you?", "Fix:", "Severity and status:",
                "Status as recorded:", "Not done:"}
LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]*)\)")


def git_show(ref, path):
    return subprocess.run(["git", "-C", REPO_ROOT, "show", f"{ref}:{path}"],
                          check=True, capture_output=True, text=True).stdout


def list_pages(ref):
    out = []
    for d in PAGE_DIRS:
        names = subprocess.run(["git", "-C", REPO_ROOT, "ls-tree", "--name-only", f"{ref}:{d}"],
                               check=True, capture_output=True, text=True).stdout.split("\n")
        out += [f"{d}/{n}" for n in sorted(names) if PAGE_RE.match(n)]
    return out


def original_text(ref, path, all_pages):
    """The page before the split: itself at `ref`, or, once split there, its evidence file without the two added lines."""
    epath = path[:-3] + ".evidence.md"
    if subprocess.run(["git", "-C", REPO_ROOT, "cat-file", "-e", f"{ref}:{epath}"], capture_output=True).returncode:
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
            else:
                m = re.match(rf"^({SEV}): (.*)$", text)
                ok = bool(m) and severity_ok(m.group(1), m.group(2))
            if not ok:
                bad(n, s, "heading is not structural and not cut from the original")
            continue
        s = re.sub(r"^(?:- |\d+\. )", "", s)
        if s in ("Nothing found.",):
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
            ok = value == "see the verdict above" or (value == "nothing found" and bool(re.search(
                r"No API key and no message was found|No way was found for the app to pass", original)))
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


def check_page(path, ref, all_pages, anchors):
    problems, notes = [], []
    names = {os.path.basename(p) for p in all_pages}
    original = original_text(ref, path, all_pages)
    epath = path[:-3] + ".evidence.md"
    try:
        reader = open(os.path.join(REPO_ROOT, path)).read()
        evidence = open(os.path.join(REPO_ROOT, epath)).read()
    except FileNotFoundError as e:
        return [f"missing file: {e.filename}"], notes, None
    title = expected_title(path, all_pages)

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


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pages", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--ref", default="origin/main")
    args = ap.parse_args()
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
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
