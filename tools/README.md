# tools

Stdlib-only scripts. None of them writes a page: they detect, resolve and
gate; the claims are written by review and checked by a person. The procedure
that ties them together is [`RUNBOOK.md`](RUNBOOK.md) (driven by the
`/audit-drift` skill in `.claude/skills/audit-drift/`).

| script | question it answers | run |
|---|---|---|
| [`fleet_drift.py`](fleet_drift.py) | Is what near.ai is running still what this repo has reviewed? Fetches every host's live attestation, hash-checks the measured compose and the log-pinned recipe, diffs the in-scope identities against `index.json`. Exit 0 = nothing unaudited. | `python3 tools/fleet_drift.py [--json out.json]` — daily via `.github/workflows/fleet-drift.yml`, which files an issue on drift |
| [`client_drift.py`](client_drift.py) | Does every App Store tag of teemoonai/teemoon-ios have a page under `client/teemoon-ios/` that pins the commit the tag points at? The client has no attestation, so the tag→sha binding is the identity. Exit 0 = every release audited. | `python3 tools/client_drift.py [--json]` — daily via `.github/workflows/client-drift.yml`, which files an issue on drift |
| [`split_page.py`](split_page.py) | Splits a client release page into a short reader page (same path) and `<page>.evidence.md`, the full record. It moves text and writes none. Layout: [`client/PAGE_TEMPLATE.md`](../client/PAGE_TEMPLATE.md). | `python3 tools/split_page.py --all` (or one page path; `--ref`, `--from-evidence`) |
| [`check_split.py`](check_split.py) | Proves a split: every line of the original is in the evidence file, every evidence link resolves, the reader page has no table, long line or long heading, and each of its sentences is in the original word for word. Exit 0 = every page passes. | `python3 tools/check_split.py --all` |
| [`prep_drift.py`](prep_drift.py) | What exactly needs reviewing right now, and what can be handed to the reviewer instead of rediscovered? Re-runs the sweep, says what moved since the issue, samples deeply enough to find a second CVM behind one name, and writes a brief block per target with its evidence: the recipe at its pinned commit, the patch against the audited base, which revision last created each running container, the source diff between an image's old and new pins. Writes nothing in the repo. Exit 0 = nothing to commission. | `python3 tools/prep_drift.py [--issue N] [--samples 24] [--out DIR]` — step 0 of the runbook |
| [`resolve_identity.py`](resolve_identity.py) | What source tree is this image digest built from, and how strong is the binding? Walks signed attestation → OCI label → release tag → ARG fingerprint → UNRESOLVED and prints a reviewer-ready block. | `python3 tools/resolve_identity.py --brief <image>@sha256:<digest>` |
| [`index_page.py`](index_page.py) | Publish a finished page: infer its gate from the frozen path, refresh every page's verdict, finding headings and (for LEAKS pages) the `## exposure:` scope line into `index.json`, validate the whole index. Refuses to gate INCONCLUSIVE pages; `--commit` adds a `sources` pin only for a real digest→commit binding. | `python3 tools/index_page.py <page> [--commit repo@sha] [--no-gate]`, `--validate` |

Two cautions learned the hard way: run `index_page.py` only when no half-written
page is on disk (it reads every page's verdict line verbatim), and treat the
digests in a drift issue as a snapshot — the fleet redeploys mid-session.
