# teemoon for iPhone 1.0.6 (TestFlight build 60)

## verdict: QUALIFIED-PASS

- keys: no new host;
- every provider key still leaves only in a request to the endpoint it was saved with (the 1.0.5 sites re-read at their new lines, none added, none removed; the near.ai signature fetch keeps its gateway host and key; the two new NVIDIA attestation calls and the first-send probe to the user's own self-hosted server carry no key; the attestation,
  - key-check and search requests move off the default session onto an ephemeral session with no cache);
- one new non-secret header, a per-chat routing id (an HMAC of the thread id under a per-Keychain secret — AfterFirstUnlock, not synchronizable, so it restores with an encrypted backup — that never leaves the Keychain) to Fireworks, xAI and OpenRouter only, never near.ai, NVIDIA or a home server;
- messages: the send gate is still one definition and also governs Think Harder and the effort-refusal retry, which is rebuilt and re-sealed from plaintext with fresh per-field envelopes under the same session client key and keeps nothing from the 400 body;
- reasoning_effort and, on Think Harder, max_tokens are plaintext fields beside the sealed messages on near.ai, by protocol and disclosed;
- the replaced reply never reaches the model;
- a stop now cancels the request and a late reply is neither drawn nor saved;
- the request-body sort touches the plaintext nowhere new;
- on-device thought reaches neither the store, the card nor a log;
- the kept on-device conversation is memory only, released on background, memory warning, dead engine, chat delete and the next on-device turn, not on a thread or cloud switch;
- deleted chats are scrubbed from the store at the next launch and from the index at delete time, on the two chat-delete paths only (replaced and retried replies are not, inside the protected files, a note);
- the Confidential tree's signature verifier is fixed as the SDK comparison asked (kind branch and signing_algo, model prefix, ed25519 against the quote-bound key, rotation path deleted, gateway signer never verified), NRAS tokens are signature-, issuer-, window- and nonce-checked, the TCB allow-list is the SDK's, the TLS probe quote is DCAP-verified,
  - a pending verdict refuses the send;
- still open there and stated in ATTESTATION.md: the model compose and os_image_hash unbound, only the first model report verified, no OHTTP, no x-no-aliasing, the debug bit resting on a binary;
- one new INFO, a verification label not a sink (the key-binding properties behind the model-signer verdict never read whether their quote verified; the DCAP gate blocks a send before any reply is labelled; no test covers it), nothing new above INFO;
- the system-prompt LOW carries under the user's waiver, the catalogue INFO carries, the log LOW stays CLOSED;
- the on-device runtime binary is the same pin as at 1.0.4, not re-checked;
- runtime pass and binary binding are the orchestrator's;
- addendum 2026-11-06: one MEDIUM (ARMED) gate finding — the hard block for a recipe-hash mismatch is inert whenever an image is unpublished-only, which every near.ai session is, so such a send goes out with no ask while the chip says blocked, still sealed to the attested key;
- fix in 1.1.0 — and two LOW display-honesty findings

- **Keys and messages:** see the verdict above
- **Open issues:** 1 low
- **Minor notes:** 2
- **Fixed:** 1
- **Raised in dated addenda:** 2 medium, 2 low
- **Commit:** 06cd6f6 (in full: commit `06cd6f6ed56f636d9dde4b1bdc1fcf600825f34a`)
- **Build:** 60
- **Not done:** see [Not traced (explicit)](tf-1.0.6-60-06cd6f6.evidence.md#not-traced-explicit)

Details are in the [evidence file](tf-1.0.6-60-06cd6f6.evidence.md).

## Open issues

### Low: The user-edited system prompt is stored in UserDefaults, outside the …

- **Status as recorded:** LOW (deployed: yes — since 1.0, carried)
- [Evidence](tf-1.0.6-60-06cd6f6.evidence.md#low-deployed-yes--since-10-carried--the-user-edited-system-prompt-is-stored-in-userdefaults-outside-the-protected-store-and-inside-backups)

## Other checks

- **Minor note:** A truncated hash of a keyed provider's API key is written to a catalogue …
  - **Status as recorded:** INFO (deployed: yes — since 1.0.4, carried)
  - [Evidence](tf-1.0.6-60-06cd6f6.evidence.md#info-deployed-yes--since-104-carried--a-truncated-hash-of-a-keyed-providers-api-key-is-written-to-a-catalogue-file-and-is-never-removed)
- **Minor note:** Two key-binding checks read a quote's `report_data` without reading …
  - **Status as recorded:** INFO (deployed: yes)
  - [Evidence](tf-1.0.6-60-06cd6f6.evidence.md#info-deployed-yes--two-key-binding-checks-read-a-quotes-report_data-without-reading-whether-that-quote-verified)

## Fixed

- **Low:** Reply text and model-written tool arguments were interpolated into …
  - **Status as recorded:** LOW (deployed: yes — since 1.0; **CLOSED at 1.0.5 build 43**, `f742cc7`; stays closed)
  - [Evidence](tf-1.0.6-60-06cd6f6.evidence.md#low-deployed-yes--since-10-closed-at-105-build-43-f742cc7-stays-closed--reply-text-and-model-written-tool-arguments-were-interpolated-into-unfenced-log-statements)

## Addenda

- **2026-10-22:** build 59: `d7ac963` → `378f8ba` (orchestrator, 2026-10-22)
  - [Evidence](tf-1.0.6-60-06cd6f6.evidence.md#addendum--build-59-d7ac963--378f8ba-orchestrator-2026-10-22)
- **2026-11-06 · 1 medium, 2 low:** two display defects reported by the developer, read at `ab64f15` (orchestrator)
  - [Evidence](tf-1.0.6-60-06cd6f6.evidence.md#addendum--2026-11-06-two-display-defects-reported-by-the-developer-read-at-ab64f15-orchestrator)
- **2026-11-19 · Medium:** only the first listed model enclave is verified, and the enclaves share one key (orchestrator)
  - [Evidence](tf-1.0.6-60-06cd6f6.evidence.md#addendum--2026-11-19-only-the-first-listed-model-enclave-is-verified-and-the-enclaves-share-one-key-orchestrator)

## Evidence and review

- [Full evidence](tf-1.0.6-60-06cd6f6.evidence.md)
- [Not traced (explicit)](tf-1.0.6-60-06cd6f6.evidence.md#not-traced-explicit)
- [Runtime](tf-1.0.6-60-06cd6f6.evidence.md#runtime)
- [Runtime pass (method §4b) — 2026-10-22, build 58](tf-1.0.6-60-06cd6f6.evidence.md#runtime-pass-method-4b--2026-10-22-build-58)
- [Mutation checks (orchestrator)](tf-1.0.6-60-06cd6f6.evidence.md#mutation-checks-orchestrator)
- [Residuals — by design, stated not hidden](tf-1.0.6-60-06cd6f6.evidence.md#residuals--by-design-stated-not-hidden)
- [Controls that would change the verdict](tf-1.0.6-60-06cd6f6.evidence.md#controls-that-would-change-the-verdict)
- [Verdict: QUALIFIED-PASS](tf-1.0.6-60-06cd6f6.evidence.md#verdict-qualified-pass)

- independent AI source review, Claude Fable 5.1 (reviewer A), 2026-10-22 — delta from [`tf-1.0.5-43-705764b.md`](tf-1.0.5-43-705764b.md) (`705764b` = App Store 1.0.5 (43), code-identical to public `v1.0.5` → `304d6bd`), plus a full read of `teemoon/Confidential/` (38 files) against the near.ai SDK comparison; static source read; blinded from the second reviewer;
- skeleton page written before the first source read.
- Runtime pass and binary check are the orchestrator's.
- Method: [`/client/method.md`](/client/method.md)
