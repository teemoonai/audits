# index.json and path format

for developers of software that reads this repository. teemoon builds its audit links from these rules, so the paths are frozen.

## path spec (frozen — this is API)

```
images/<registry>/<namespace>/<name>/sha256-<64 hex>.md      ← the review of that build
images/<registry>/<namespace>/<name>/tag-<tag>.md            ← tag-addressed review (tag-pinned images only)
manifests/<owner>/<repo>/<path minus .yaml>/sha256-<file_sha256>.md
manifests/measured/sha256-<compose_hash>.md
os/sha256-<os_image_hash>.md                                 ← the guest-OS review
index.json
```

`index.json` gates every link: `images` (ref → digests), `tagAudits` (ref →
tags), `manifests` (path → `file_sha256`), `measured` (`compose_hash`), and
`os` (`os_image_hash`). A missing/empty key means nothing published in that
layer → no link.

**`verdicts` (additive, optional): page path → that page's own verdict line.**
A link alone cannot say what a review *found* — "a page exists" and "the
review found nothing" are different facts, and an audit link with no verdict
beside it reads as reassurance. This repo publishes verdicts ranging from
"PRIVATE at deployed flags" to "COMPROMISABLE by credentialed operator" to
"INCONCLUSIVE — no build attestation exists", and a client that renders all of
them identically is overclaiming on behalf of the ones that found something.
So the verdict travels with the link. The value is copied from the page's
`## verdict:` heading — the reviewer's wording, which clients may truncate or
restyle for display but must not soften: a rendering that drops the class or
the caveats is overclaiming. A page missing from `verdicts` means the client
must fall back to neutral copy, **never** to reassuring copy.

**Each page is two files.** `<page>.md` is a short reader page, made to be
read on a phone: the class in the `## verdict:` heading, the verdict sentence
under it, a facts list and one short entry per finding. `<page>.evidence.md`
beside it is the full record as the reviewer wrote it, unchanged. The reader
page is cut from the record by `tools/split_server_page.py` and adds no claim
of its own. `index.json` is derived from the record: `verdicts` carries the
record's whole `## verdict:` line, and each `findings` anchor is a target on
the reader page, in front of that finding's entry.

**`verdictClass` and `findings` (additive, optional): the machine-readable
layer.** Both are derived mechanically from each page's own text by the
indexer — never authored there. `verdictClass` maps page path → the class the
verdict line opens with (`private` / `leaks` / `compromisable` /
`qualified-pass` / `inconclusive`), so a client can badge and color-code
without parsing prose. `findings` maps page path → the page's
`### SEVERITY (deployed: …) — title` finding headings as
`{severity, deployed, qualifier, title, anchor}`, so a client can list a
node's plaintext-egress findings — deployed-ON separated from latent — across
every page its attestation keys into, each linking to its evidence via the
anchor. Both fail soft: a page the extraction rules cannot read is omitted,
and the client falls back to the neutral treatment above.

**`exposure` (additive, optional): how much a LEAKS verdict means.** A class
says plaintext reaches a sink; it does not say how much or how often, and a
client that renders every LEAKS the same way ("its logs copy what you type")
overstates a one-value-per-rare-trigger finding as wholesale logging — which
happened. So a LEAKS page carries one more machine-read line directly under
its verdict, `## exposure: <scope> — <sentence>`, and the indexer copies it to
`exposure` as `{scope, summary}`. `scope` is one of `wholesale` (every
request's content, or every reply, reaches the sink), `conditional` (content
reaches the sink only on a stated trigger, and then one bounded piece of it)
or `metadata` (no message content). `summary` is the reviewer's own
one-sentence statement of what leaks and when, shipped verbatim. A client
keys its LEAKS copy on `scope` and shows `summary`; a LEAKS page without a
readable line is omitted and the client falls back to neutral copy, never to
the worst case.

**`incidents` (additive, 2026-11-25): a provider's security incident.** A review
reads code; it cannot see that someone broke into the running service. A page under
`incidents/` records such an event from its public sources, and makes no verdict.
Its machine-read lines sit directly under the title, inside an HTML comment so
GitHub does not render them as headings (the indexer reads them there):
`## incident: <open|closed> — <sentence>`, `## incident-scope: provider:<id>[,
image:<repo>@sha256:<digest>][, model:<model id>]`, `## incident-window: <from>
[<to>]` and `## incident-sources: <url>[, <url>]`. The indexer copies them to
`incidents[page]` as `{status, summary, scope: [{kind, id}], window: {from, to},
sources}`; `--validate` fails a page it cannot read. `status` is `open` while the
provider has not said the cause is fixed and closed, `closed` after. `scope` always
names the provider and may narrow to image digests or model ids when the sources do;
a client matches an incident to a chat by the narrowest scope given (an image on the
chat's path, else the model, else every chat with that provider). `summary` is
shipped verbatim. Warning rule (2026-11-25): a matching incident sets the
everyday warning while `open`, and while `closed` until 30 days after `window.to`;
after that it shows in the expert view only.

**`exposure[page].services` and `scope_kind` (additive, 2026-11-06): which
chat a LEAKS verdict is about.** A recipe file runs many services, and a leak
in one of them (the FLUX engine in `small-models`) is not a leak of a chat
that never passes through it (a Qwen3.8 chat on the same CVM). So a LEAKS
recipe page carries `## exposure-services: <service>[, <service>…]` directly
under its exposure line — the compose service names, as written in the
recipe, whose request path carries the leak — and the indexer copies them to
`services` with `scope_kind: "recipe"`; `--validate` fails a gated LEAKS
recipe page without a readable list. An image page's scope is the image
itself (`scope_kind: "image"`, no list): its leak is on the path when a path
service runs that image. A client computes the chat's path per CVM from
evidence it already holds, by host name, never by model id (on gpu04 both
GLM proxies declare the same `MODEL_NAME`): (1) ingress — the running
service with published `ports:` whose nginx config has a `server` block whose
`server_name` matches the host it connected to; that block's `location /`
`proxy_pass` target, or the `set $var http://<service>:<port>` it references
in the same location, names the proxy service; (2) the proxy's
`VLLM_BACKEND_URLS` (comma-separated `http://<service>:<port>`), else
`VLLM_BASE_URL`, names the engine services (the literal default of a
`${VAR:-default}` counts; an override is unrecorded); (3) the path is the
ingress, the proxy and those engines, each attributed to the recipe revision
that created it by the per-service running table, plus the image each runs
(a `build:` service resolves to its `FROM` digest). A LEAKS page counts for
the chat when it is a recipe page with a `services` entry on the path, or an
image page whose digest a path service runs. Where the path cannot be
derived — no `server_name` match, an unresolvable `proxy_pass`, a non-literal
backend list, a path service with no attributed revision — the client counts
every LEAKS page on the CVM. The near-attestation fixture carries one case of
each kind.

**Tag-addressed pages (additive):** some attested manifests pin an image only
by tag — no digest exists anywhere in the attestation chain, so a
`sha256-*.md` page would claim a byte-identity the attestation doesn't
provide. Those images get `tag-<tag>.md` pages instead, gated by the
`tagAudits` index key. A tag-addressed page covers the tag string and its
deployed configuration, **never bytes** — the registry can serve different
bytes under the same tag with no attestation-visible trace, and each page
says so. This is an additive sibling to the digest pattern, not a
replacement; digest-pinned images keep digest pages.

Normalization rules (implemented identically in the app; never changed):

1. Bare Docker Hub refs gain `docker.io/`; official single-name images gain
   `library/`.
2. Tags are stripped; the digest is the identity. Exception: tag-addressed
   pages, where the attestation provides no digest — there the verbatim tag
   is the (weaker) identity.
3. Digest filenames are `sha256-` + 64 lowercase hex + `.md`; tag filenames
   are `tag-` + verbatim tag + `.md`.
4. Manifest paths come verbatim from the signed action log, minus `.yaml`.
5. Coordinates — org `teemoonai`, repo `audits`, branch `main` — are
   permanent. Content is append-only: pages are added or corrected in place;
   paths are never renamed or moved. `index.json` carries `"schema": 1` and
   evolves by **additive optional keys** within it; only a change that breaks
   an existing reader — removing/retyping a required key, changing a path
   rule — adds a new tree/schema beside this one.

## What is API here, and what is not

This repo is two things in one tree — **the artifact the app reads**, and **the
machinery that maintains it**. They have different guarantees, and confusing them
matters: a reader checking a claim needs to know which files are claims.

**Tier 1 — the endpoint. Frozen; this is API.**
`index.json`, `images/`, `manifests/`, `os/`. What is frozen, precisely: the
**paths** (clients construct them from attested fields — a rename breaks
released software), the **required index keys** (`schema`, `images`,
`manifests`, `measured`) and the **normalization rules** above. What is not:
page *content* evolves (corrections in place, append-only), and `index.json`
grows by **additive optional keys** — a client that ignores them keeps
working, which is why `verdicts`, `verdictClass` and `findings` could land
without a schema bump. The lineage `README.md` files inside these directories
are tier 2, not tier 1: linkable, but no client constructs their paths.

**Tier 2 — reachable from a published page. Frozen in practice.**
The honest rule is transitive: **anything a published page links to, directly
or through another note, moves only with tier-1 care**, because renaming it
breaks live links in published reviews. Today that closure is
`notes/method.md` (linked from every page), `notes/ARCHITECTURE.md`,
`notes/audit-surface.md` (reached via `method.md`),
`notes/reviewer-comparison-2026-08-03.md` (reached via `audit-surface.md`),
`notes/teemoon-ios-plaintext-audit.md` (reached via `ARCHITECTURE.md`; now the
entry to the client tree), and everything under `client/` — plus the in-tree
lineage READMEs. Notes outside that closure are editorial
and may be reorganised freely.

**Tier 3 — machinery. Free to change.**
`tools/`, `.github/`, `.claude/`. The drift detector, the identity resolver, the
indexer, and the orchestration skill. No client reads any of it.

`acknowledged.json` sits at the root beside `index.json` rather than under
`tools/`, because it is not tooling config: one file says what *is* audited, the
other says what is knowingly running **un**audited. Burying the second inside a
scripts directory would hide exactly the fact a sceptical reader most wants.

**The rule that matters:** *nothing in `tools/` may write a page.* The tooling
reports, validates and gates; the claims are written by review and verified by a
human before publication. `index_page.py` gates a link only after a page exists
and states its own verdict, and refuses outright to gate a page whose verdict is
INCONCLUSIVE — a gated link renders in-app as "source reviewed", which is a claim
such a page does not make.

Why one repo rather than two: a page, its `index.json` gate and its verdict have
to land in a single commit, or there is a window where the index gates a page
that does not exist. And keeping the tooling beside the claims is the point — you
can read exactly what produced them and re-run it, which is what
"[don't trust any one tool](/notes/method.md)" requires.
