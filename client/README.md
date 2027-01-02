# client — the teemoon app on your device

## Current releases

The audit of the newest release of each app. Each page opens with its verdict.

- **iPhone 1.3.1 (78)**: [`v1.3.1` → `05b9ed0`](teemoon-ios/v1.3.1-05b9ed0.md). QUALIFIED-PASS.
- **Android 1.3.3 (3925)**: [`v1.3.3-3925` → `5efdc05`](teemoon-android/v1.3.3-3925-5efdc05.md). QUALIFIED-PASS.

Every earlier release is listed below, under its platform.

## What this tree audits

> **teemoonai/audits** — the client side of the one question. Method:
> [`method.md`](method.md) · Architecture: [`ARCHITECTURE.md`](ARCHITECTURE.md) ·
> Surface: [`audit-surface.md`](audit-surface.md) · Page layout: [`PAGE_TEMPLATE.md`](PAGE_TEMPLATE.md) · Server side: [`/README.md`](/README.md).

The other end of the end-to-end encryption. The app composes every prompt and
decrypts every reply, so it holds your plaintext unconditionally — that is
structural, not a finding. This tree answers two questions, keys first
because in a bring-your-own-key app the key is the asset the app alone
custodies and the one most easily leaked: **can your provider API key reach
anywhere but the Keychain and the provider it belongs to?** And the same
question the server-side pages answer for each attested image: **can anything
on the device copy your plaintext to a place you did not intend** — a log, an
unprotected or backed-up file, the system pasteboard, or a network destination
other than the sealed send path you chose?

**One page per audited release, named by tag and commit.** A client build has no
attested digest: nothing measures an App Store binary, and Apple re-signs and
thins what the developer uploads. The identity a page can honestly claim is the
**git commit the release tag points at**, so pages are named
`<tag>-<short sha>.md` and each pins the full sha. What binds the binary on your
phone to that commit is the developer's word — [`method.md` §5](method.md#5-reproducing-the-scope-dont-trust-2s-table)
says what you can do about that (build it yourself), and no page here claims
more.

**The audited commit is the tagged commit (from 1.1.0).** For 1.0.5 and 1.0.6 the
iOS audit ran on the TestFlight build commit and the public tag was cut afterwards
as a scrub of that tree, so each of those releases has two pages: the review on
the `tf-…` page and a `v<tag>-<sha>.md` page that pins the tagged commit and
carries [`tools/public_tag_check.py`](../tools/public_tag_check.py)'s result (no
non-comment line differs) so the verdict carries. From 1.1.0 the release is cut,
tagged and audited on one public commit and there is nothing to compare.

## teemoon-ios (iPhone)

Source: [github.com/teemoonai/teemoon-ios](https://github.com/teemoonai/teemoon-ios),
AGPL-3.0. iPhone-only (`TARGETED_DEVICE_FAMILY = 1`); the tree's `#if os(macOS)`
branches are not a shipped product. The Android client is a separate codebase
with its own lineage below.

### audited releases

Each line: the App Store release, its page (named by tag and commit) and the verdict with the
findings still open. Each page gives the full verdict, how it was reviewed and every finding.

- **1.3.1 (78)**: [`v1.3.1` → `05b9ed0`](teemoon-ios/v1.3.1-05b9ed0.md). QUALIFIED-PASS; 2 MEDIUM and 12 LOW open.
- **1.3.0 (77)**: [`v1.3.0` → `eb2426a`](teemoon-ios/v1.3.0-eb2426a.md). QUALIFIED-PASS; 2 MEDIUM and 11 LOW open.
- **1.2.1 (74)**: [`v1.2.1` → `980356a`](teemoon-ios/v1.2.1-980356a.md). QUALIFIED-PASS; 1 MEDIUM and 7 LOW open.
- **1.2.0 (73)**: [`v1.2.0` → `a46527f`](teemoon-ios/v1.2.0-a46527f.md). QUALIFIED-PASS; 1 MEDIUM and 4 LOW open.
- **1.1.1 (65)**: [`v1.1.1` → `fbadfad`](teemoon-ios/v1.1.1-fbadfad.md). QUALIFIED-PASS; 1 MEDIUM and 2 LOW open.
- **1.1.0 (62)**: [`v1.1.0` → `6c5f7a2`](teemoon-ios/v1.1.0-6c5f7a2.md). QUALIFIED-PASS; 1 MEDIUM (added 2026-11-19) and 3 LOW open, 6 INFO.
- **1.0.6 (60)**: review on [`tf/1.0.6-60` → `06cd6f6`](teemoon-ios/tf-1.0.6-60-06cd6f6.md); public tag, code-identical, [`v1.0.6` → `ab64f15`](teemoon-ios/v1.0.6-ab64f15.md). QUALIFIED-PASS; 1 new INFO, the system-prompt LOW waived.
- **1.0.5 (43)**: review on [`tf/1.0.5-43` → `705764b`](teemoon-ios/tf-1.0.5-43-705764b.md); public tag, code-identical, [`v1.0.5` → `304d6bd`](teemoon-ios/v1.0.5-304d6bd.md). QUALIFIED-PASS; nothing new; the log LOW closed, the system-prompt LOW waived.
- **1.0.4 (38)**: [`v1.0.4` → `3abe3e2`](teemoon-ios/v1.0.4-3abe3e2.md). QUALIFIED-PASS; a LOW found here (log lines with reply text, since 1.0), the system-prompt LOW carries, 1 INFO.
- **1.0.3 (35)**: [`v1.0.3` → `7edcb55`](teemoon-ios/v1.0.3-7edcb55.md). QUALIFIED-PASS; the key-in-URL-cache MEDIUM closed, the system-prompt LOW carries.
- **1.0.2 (33)**: [`v1.0.2` → `21d534e`](teemoon-ios/v1.0.2-21d534e.md). QUALIFIED-PASS; a MEDIUM found here (the near.ai key at rest in the URL cache, since 1.0, fixed in 1.0.3) and a LOW (the system prompt in UserDefaults).
- **1.0.1 (26)**: [`v1.0.1` → `0dfad8b`](teemoon-ios/v1.0.1-0dfad8b.md). QUALIFIED-PASS (carried); no app-code change from 1.0.
- **1.0 (25)**: [`v1.0.0` → `2d9e206`](teemoon-ios/v1.0.0-2d9e206.md). QUALIFIED-PASS; 1 HIGH fixed before publish; the 1.0.2 MEDIUM and LOW are present here.

A release not listed here has not been audited. The same fail-closed rule the
server-side pages follow applies: no page, no claim.

### what "the client" contains

At every audited release the shipping tree is the app target `teemoon/`, three
local packages (`Packages/LiteRTLM` — Google's LiteRT-LM on-device runtime,
vendored; `Packages/ModelBackend` — the transport-agnostic generation seam over
Hugging Face's `AnyLanguageModel`; `Packages/TDXQuoteVerifier`), the vendored
markdown renderer `Vendor/textual`, and the SPM dependencies pinned in
`Package.resolved`. Test targets are not shipped and are outside every page's
scope. [`ARCHITECTURE.md`](ARCHITECTURE.md) maps where plaintext lives in that
tree and every sink each page has to clear.

## teemoon-android (Android)

Source: github.com/teemoonai/teemoon-android, AGPL-3.0 (private at the time of
the first review). Release tags are `vX.Y.Z[-build]`, one per store release.
A GitHub release whose notes record a **verified** reproducible build binds that
APK to its tag — stronger than the iOS binding, and only for that APK: the Play
build can come from a different commit (1.0.4 (3908) did).

Each line: the Google Play release, its page and the verdict with the findings still open.

- **1.3.3 (3925)**: [`v1.3.3-3925` → `5efdc05`](teemoon-android/v1.3.3-3925-5efdc05.md). QUALIFIED-PASS; 1 MEDIUM and 9 LOW open.
- **1.3.2 (3924)**: [`v1.3.2-3924` → `2510099`](teemoon-android/v1.3.2-3924-2510099.md). QUALIFIED-PASS; 1 MEDIUM and 9 LOW open.
- **1.3.1 (3923)**: [`v1.3.1-3923` → `860b89d`](teemoon-android/v1.3.1-3923-860b89d.md). QUALIFIED-PASS; 1 MEDIUM and 8 LOW open.
- **1.3.0 (3922)**: [`v1.3.0-3922` → `2921181`](teemoon-android/v1.3.0-3922-2921181.md). QUALIFIED-PASS; 1 MEDIUM and 7 LOW open.
- **1.2.1 (3921)**: [`v1.2.1-3921` → `b961911`](teemoon-android/v1.2.1-3921-b961911.md). QUALIFIED-PASS; 1 MEDIUM and 9 LOW open.
- **1.2.0 (3920)**: [`v1.2.0-3920` → `0f23a0b`](teemoon-android/v1.2.0-3920-0f23a0b.md). QUALIFIED-PASS; 1 MEDIUM and 5 LOW open.
- **1.1.1 (3919)**: [`v1.1.1-3919` → `be4111e`](teemoon-android/v1.1.1-3919-be4111e.md). QUALIFIED-PASS; 1 MEDIUM (narrowed) and 1 LOW open.
- **1.1.0 (3918)**: [`v1.1.0-3918` → `ee2c8b3`](teemoon-android/v1.1.0-3918-ee2c8b3.md). QUALIFIED-PASS; 1 MEDIUM (added 2026-11-19) and 1 LOW open, 11 INFO.
- **1.0.6 (3917)**: [`v1.0.6-3917` → `63cef55`](teemoon-android/v1.0.6-3917-63cef55.md). QUALIFIED-PASS; 1 INFO.
- **1.0.5 (3916)**: [`v1.0.5-3916` → `34e5566`](teemoon-android/v1.0.5-3916-34e5566.md). QUALIFIED-PASS; nothing open.
- **1.0.5 (3915)**: [`v1.0.5-3915` → `d8e6854`](teemoon-android/v1.0.5-3915-d8e6854.md). QUALIFIED-PASS; nothing open.
- **1.0.4 (3913)**: [`v1.0.4-3913` → `317b040`](teemoon-android/v1.0.4-3913-317b040.md). QUALIFIED-PASS; nothing open.
- **1.0.4 (3912)**: [`v1.0.4-3912` → `7f504ca`](teemoon-android/v1.0.4-3912-7f504ca.md). QUALIFIED-PASS; nothing open.

The GitHub APK 1.0.4 (3910), Play production 1.0.4 (3908) and the tag `v1.0.4`
have no public page: the 3910 review and the candidate reviews that led to 3912
are the auditor's working pages, summarised in the 3912 page's lineage.
