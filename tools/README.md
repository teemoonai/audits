# tools

Stdlib-only scripts. None of them writes a page: they detect, resolve and
gate; the claims are written by review and checked by a person. The procedure
that ties them together is [`RUNBOOK.md`](RUNBOOK.md) (driven by the
`/audit-drift` skill in `.claude/skills/audit-drift/`).

| script | question it answers | run |
|---|---|---|
| [`fleet_drift.py`](fleet_drift.py) | Is what near.ai is running still what this repo has reviewed? Fetches every host's live attestation, hash-checks the measured compose and the log-pinned recipe, diffs the in-scope identities against `index.json`. Reads two evidence shapes and prints the platform per machine: Intel TDX (parts from the signed action log) and AMD SEV-SNP (no manager, no log: parts from the measured compose, whose hash is followed to HOST_DATA of the hardware report). It does not verify AMD's signature, the launch measurement, freshness or the Intel quote, and prints that line on every run. Exit 0 = nothing unaudited, 1 = something unaudited, 2 = could not tell (an integrity break, a shape it cannot read, or its own failure). | `python3 tools/fleet_drift.py [--json out.json]` — daily via `.github/workflows/fleet-drift.yml`, which files an issue on drift |
| [`client_drift.py`](client_drift.py) | Does every App Store tag of teemoonai/teemoon-ios have a page under `client/teemoon-ios/` that pins the commit the tag points at? The client has no attestation, so the tag→sha binding is the identity. Exit 0 = every release audited. | `python3 tools/client_drift.py [--json]` — daily via `.github/workflows/client-drift.yml`, which files an issue on drift |
| [`split_page.py`](split_page.py) | Splits a client release page into a short reader page (same path) and `<page>.evidence.md`, the full record. It moves text and writes none. A page `origin/main` does not hold yet is read from HEAD; a record in the working tree that is the published one plus dated addenda is kept, and any other difference stops the run. Layout: [`client/PAGE_TEMPLATE.md`](../client/PAGE_TEMPLATE.md). | `python3 tools/split_page.py --all` (or one page path; `--ref`, `--from-evidence`) |
| [`split_server_page.py`](split_server_page.py) | The same split for an audit page under `images/`, `manifests/` or `os/`: the page keeps its path and becomes a short reader page; the full record moves unchanged to `<page>.evidence.md` (a link to a section of another page is pointed at that page's evidence file). `index_page.py` reads a page's verdict, exposure lines and finding headings from the evidence file and keys them by the page's path, so `index.json` does not change; the reader page carries an `<a id>` target for each finding anchor the apps open. Run it on a new page before gating. A record is edited in the evidence file, then `--from-evidence` rebuilds the reader page. | `python3 tools/split_server_page.py <page>` (or `--all`; `--ref`, `--from-evidence`) |
| [`check_split.py`](check_split.py) | Proves a split: every line of the original is in the evidence file, every evidence link resolves, the reader page has no table, long line or long heading, and each of its sentences is in the original word for word. For a client page from 1.2.0 on it also proves that "Keys and messages" is no issue and is followed by the "Is my data safe?" paragraph, and that each finding stands under the group the record puts it in, below the record's own definition of that group. For a server page it also proves that the index entries the apps read are unchanged and that every finding anchor in `index.json` has its target on the reader page. A published client record may differ from the ref only by appended `## Addendum YYYY-MM-DD — …` sections and a `; see the addendum of YYYY-MM-DD` clause at the end of its verdict line; what was accepted is printed per page, and anything else fails. Exit 0 = every page passes. | `python3 tools/check_split.py --all` (server pages, then client pages; `--server`, or one page path) |
| [`prep_drift.py`](prep_drift.py) | What exactly needs reviewing right now, and what can be handed to the reviewer instead of rediscovered? Re-runs the sweep, says what moved since the issue, samples deeply enough to find a second CVM behind one name, and writes a brief block per target with its evidence: the recipe at its pinned commit, the patch against the audited base, which revision last created each running container, the source diff between an image's old and new pins. Writes nothing in the repo. Exit 0 = nothing to commission. | `python3 tools/prep_drift.py [--issue N] [--samples 24] [--out DIR]` — step 0 of the runbook |
| [`resolve_identity.py`](resolve_identity.py) | What source tree is this image digest built from, and how strong is the binding? Walks signed attestation → OCI label → release tag → ARG fingerprint → UNRESOLVED and prints a reviewer-ready block. | `python3 tools/resolve_identity.py --brief <image>@sha256:<digest>` |
| [`index_page.py`](index_page.py) | Publish a finished page: infer its gate from the frozen path, refresh every page's verdict, finding headings and (for LEAKS pages) the `## exposure:` scope line into `index.json`, validate the whole index. Refuses to gate INCONCLUSIVE pages; `--commit` adds a `sources` pin only for a real digest→commit binding. | `python3 tools/index_page.py <page> [--commit repo@sha] [--no-gate]`, `--validate` |

Tests for `fleet_drift.py` run offline from cut copies of recorded reports,
one AMD and one Intel ([`tests/fixtures/`](tests/fixtures/README.md)):

```
python3 -m unittest discover -s tools/tests -v
```

They are not part of a workflow; run them before changing how a report is read.

Two cautions learned the hard way: run `index_page.py` only when no half-written
page is on disk (it reads every page's verdict line verbatim), and treat the
digests in a drift issue as a snapshot — the fleet redeploys mid-session.
