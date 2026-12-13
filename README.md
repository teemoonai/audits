# teemoon audits

Source-level reviews answering two questions about the teemoon app on your
device — **can anything exfiltrate your provider keys, or your plaintext?** —
and one about near.ai's confidential inference stack — **can anything
exfiltrate your plaintext?** The device comes first because every user has a
key at stake, whichever model they talk to. Keyed to exact identities (release
tags and commits on the client side, attested digests on the server side), so
a review only ever claims to cover the bytes it covered.

**The model: one page per audited build, named by its attested identity.**
`sha256-<digest>.md` *is* the review — verdict first, the full analysis in
`sha256-<digest>.evidence.md` beside it —
for the digest-pinned images that are the norm; a tag-pinned image (which the
attestation pins by tag, not bytes) gets a `tag-<tag>.md` page instead (see the
path spec below). A build with no page has not been audited, and the
[teemoon](https://teemoon.ai) app shows no audit link for it. Fail-closed,
never overclaim.

## The two sides of the question

Your provider keys exist in one place: your device. Your plaintext exists in
two — your device, and near.ai's sealed enclave. This repo reviews both
places, the device first, and on the device it asks about the keys first.

- **Client side — the teemoon app on your device.** Per release, named by
  tag and commit: [`client/`](client/README.md) (one page per App Store
  release), mapped by [`client/ARCHITECTURE.md`](client/ARCHITECTURE.md), with
  its own [method](client/method.md) and [audit surface](client/audit-surface.md).
  The app is the other end of the E2EE — it composes every prompt and decrypts
  every reply — and it is the only place your **provider API keys** live. In a
  bring-your-own-key app the key is the asset the app alone custodies, the one
  most easily leaked by accident (logs, caches, crash reports, URL strings),
  and the one that pays off directly for whoever takes it: a stolen key bills
  you and speaks as you. So the client audit asks about keys first: **does a
  key ever leave the Keychain for anywhere but a request to its own
  provider?** — every request that carries one is enumerated with the host it
  reaches, and the shared URL cache, logs, files, pasteboard, exported scripts
  and error records are checked for a copy. Then it asks the plaintext
  question the server side asks. Each release gets a source read and a
  **runtime pass** (the app built from the tag and run, with its endpoints,
  logs, Keychain attributes and container inspected), because the one
  deployed finding so far — the near.ai key at rest in the URL cache, fixed in
  1.0.3 and measured closed there and again at 1.0.4 — was invisible to two independent source reads and found only by
  running the app. Not gated by `index.json`: a client build carries no
  attested digest for a link to key on, and the pages say what binds the
  binary to the commit (the developer's word, or your own build). A daily
  [drift check](tools/client_drift.py) files an issue when a release has no
  page. Source: [teemoonai/teemoon-ios](https://github.com/teemoonai/teemoon-ios),
  AGPL-3.0.
- **Server side — near.ai's confidential-inference stack.** Per attested
  identity: [`images/`](images/) (each plaintext-handling image),
  [`manifests/`](manifests/) (the configs that define them), and
  [`os/`](os/) (the guest OS underneath). Mapped end to end by
  [`notes/ARCHITECTURE.md`](notes/ARCHITECTURE.md).

## Scope rule

Under end-to-end encryption, plaintext exists in exactly three places on
near.ai's side: the E2EE terminator's memory, the inference engine's memory,
and GPU memory — all inside the model CVM. An artifact is in scope **iff, per
the attested manifests, it can access that plaintext**:

- **directly** — it decrypts or computes on messages
  (`vllm-proxy-rs`, `sglang`), or
- **by capability** — privileged mounts give it process-memory or log-stream
  access (`pid: host` + `SYS_PTRACE`, `docker.sock`, container-log mounts):
  `compose-manager`, `compose-manager-launcher`, `datadog/agent`,
  `otel/opentelemetry-collector-contrib` — or GPU privilege (`SYS_ADMIN` +
  nvidia runtime over all GPUs): `nvidia/k8s/dcgm-exporter`. At the audited
  config dcgm exports telemetry counters, not content — but it is privileged
  *and* pinned only by tag (its bytes can drift under the attestation), so it
  is kept in scope for its privilege, not assumed benign for its function.
- **as the substrate** — the confidential-VM **guest OS** (kernel + rootfs) all
  of the above run on. The kernel manages every container's memory, so plaintext
  is unavoidably visible to it — the most complete view of anything in the
  enclave. Keyed by its measured `os_image_hash` ([`os/`](os/)).

The **manifests** are in scope because they *define* all of it: which images
run, their invocation flags (logging), their privileges and mounts, network
topology, and egress. Everything else — the gateway/ciphertext side, in-enclave
plumbing that only ever sees OHTTP-sealed bytes, cert/weights/registrar
sidecars — is deliberately out of scope here. (Reviews of those components
exist in the teemoon project; this repo stays scoped to the plaintext
question.)

**What this is not:** a formal third-party audit or a guarantee. Reviews are
point-in-time AI-assisted reads of published source and attested configuration
([method](/notes/method.md) — repeatable; verify everything yourself).

## How the app uses this repo

teemoon fetches [`index.json`](index.json) and shows an "audit" link on an
attestation surface **only when the exact running identity is listed** — the
link lands directly on that identity's review page. Shipped builds construct
these URLs from attested fields, which makes the layout a compatibility
contract:

## Path spec (frozen — this is API)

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
shipped verbatim. Warning rule (the maintainer, 2026-11-25): a matching incident sets the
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

## Layout

- [`images/`](images/) — per plaintext-accessing image ref: `sha256-*.md`
  review pages plus a thin `README.md` lineage index (role, audited builds and
  verdicts, observed-but-unaudited builds).
- [`manifests/`](manifests/) — the documents that define the plaintext
  environment: the log-pinned inner stack (by `file_sha256`) and the
  hardware-measured node harness (by `compose_hash`).
- [`os/`](os/) — the confidential-VM guest OS (kernel + rootfs) measured into
  the boot, keyed by `os_image_hash`: the substrate that sees all plaintext.
- [`client/`](client/) — the device side: per-release review pages for the
  teemoon iPhone app, keyed by tag and commit, asking first whether your
  provider keys can leave the Keychain for anywhere but their own provider
  and then whether plaintext can leave the send path you chose, with the
  client's own architecture map, method (source read plus a runtime pass)
  and audit surface.
- [`notes/`](notes/) — the server-side review method and deployment
  architecture (which derives the scope rule above).

## Audit policy

A new build (new digest / new file_sha256 / new compose_hash) gets a link only
after a review of that build — full or an explicitly-scoped delta review —
publishes its page. Until then the lineage README may note it as *observed,
not audited*. Corrections are made in place, never by moving pages.

## License

Documentation is licensed [CC BY 4.0](LICENSE.md). Quoted source excerpts
remain under their projects' licenses.
