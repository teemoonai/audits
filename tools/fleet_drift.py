#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""fleet_drift.py — is what near.ai is running still what this repo has reviewed?

Every page in this repo is a point-in-time claim about a configuration nobody is
watching. A verdict reads "PRIVATE at deployed flags"; the flags are in a compose
file that can be redeployed any day. This script closes that gap: it fetches the
live attestation from every host in near.ai's public directory, extracts the
identities the teemoon app would build audit links from, and diffs them against
index.json.

It answers three questions:

  1. UNAUDITED  — something in-scope is running that has no page. New links are
                  missing; users on that host see no audit where they should.
  2. UNOBSERVED — a page exists for an identity no longer seen live. Not an
                  error (node lotteries mean identities come and go), but if it
                  stays unobserved for a long time the page is describing
                  history rather than production.
  3. BROKEN     — the index gates a link whose page is absent, or a page that
                  carries no verdict. Both are contract violations.

Deterministic, stdlib only, no API keys, no LLM. Seconds to run. It never writes
to the repo and never publishes anything — it reports, and a human decides.

SCOPE. It mirrors the repo's scope rule (README) and the app's own classifier
(`PlaintextExposure.swift`): an artifact is in scope iff, per the attested
manifests, it can reach plaintext — directly (it decrypts or computes on
messages), by capability (docker socket / host pid / SYS_PTRACE / SYS_ADMIN /
container-log mounts), or as the substrate (the guest OS). Ciphertext-side
plumbing (nginx, certbot, curl, uv) is deliberately not reported, so a drift
alert always means something that matters.

INTEGRITY. Every measured compose is checked with sha256(app_compose) ==
info.compose_hash — the value sealed into the TDX quote — before anything is
extracted from it. Every model-layer recipe is fetched at the commit the signed
action log pins and hash-checked against that log's file_sha256. A mismatch is
reported as an integrity break, never silently skipped.

PLATFORMS. A report is read as one of two shapes, and the report says which per
machine. Intel TDX: a non-empty intel_quote. AMD SEV-SNP: no Intel quote, and a
dstack_attestation holding the 1,184-byte hardware report next to the mr_config
string. On SEV-SNP the compose hash is followed to the hardware report:
sha256(app_compose) == info.compose_hash == mr_config.compose_hash, and
HOST_DATA of the report == sha256("dstack-mr-config-v3:" 00 mr_config). The
guest OS hash must be the same in info, tcb_info and vm_config and equal
sha256(checksum_file). Any other shape is an integrity break: a report this
tool cannot read is never counted as "nothing new".

NO LOG EXPECTED. A machine has no signed action log to read only when BOTH
hold: its measured compose declares no manager (no service runs a
compose-manager image or mounts the Docker socket, and the pre-launch script
does not call docker) AND the report carries no compose_manager_attestation.
Then the measured compose is the whole stack and the in-scope images are taken
from it (the 1214 and Kimi machines, 2026-12-22). In every other case a missing
log is what it always was: an integrity break. A machine whose measured compose
declares a manager cannot lose its log and pass.

NOT CHECKED. This tool does not verify AMD's signature on the SEV-SNP report,
does not recompute the launch measurement behind the guest OS hash, and does
not verify the Intel quote either; the nonce it sends is not compared with the
one in the evidence, so a recorded answer reads like a fresh one. It compares
what each machine states with what has a page; it does not prove that hardware
produced the statement. The report prints this on every run.

EXIT CODES
  0  no drift: everything in-scope and live has a page, and the index is intact
  1  drift: at least one in-scope identity is running unaudited
  2  inconclusive: every host unreachable (any host, with --strict-unreachable),
     an integrity check failed, a report has a shape this tool cannot read, the
     tool itself failed, or the index is internally broken — nothing may be
     concluded about coverage

RUNNING, NOT NAMED. near.ai deploys with service-scoped `compose up`, so the
last compose_up names neither every running container nor the file each one
came from. The model layer is therefore tabulated per service from the signed
log, newest entry first (an up or down naming a service decides it; an entry
without a service list is resolved by fetching that file's service names at
its commit), and every (commit, file) pair still attributed to a running
service is reported — up to RUNNING_CAP fetched pairs per CVM, after which the
rest is said to be unresolved. The compose-manager actually running is read
from the last compose_manager_started entry and compared with the measured
default; a swap is reported, and counts as drift when the running image has
no page (2026-10-29: a320bb48 started by boot-path override on three CVMs
while the measurement still said 6e035c8f — invisible to the old ups[-1] read).

Usage:
  python3 tools/fleet_drift.py                 # human-readable report
  python3 tools/fleet_drift.py --json out.json # machine-readable, for CI
  python3 tools/fleet_drift.py --samples 5     # LB'd hosts serve different CVMs
"""

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import threading
import traceback
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

ENDPOINTS = "https://completions.near.ai/endpoints"
GATEWAY = "https://cloud-api.near.ai/v1/attestation/report"   # ?model=<id>: every enclave listed for the model
COMPOSE_REPO = "nearai/cvm-compose-files"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


RUNNING_CAP = 25                      # fetched (commit, file) pairs per CVM (the apps cap at 10; the tool can afford more)
_RECIPE_CACHE, _RECIPE_LOCK = {}, threading.Lock()


def fetch_recipe(commit, path):
    """-> (status, bytes), cached across hosts and samples by (commit, path)."""
    key = (commit, path)
    with _RECIPE_LOCK:
        if key in _RECIPE_CACHE:
            return _RECIPE_CACHE[key]
    got = get(f"https://raw.githubusercontent.com/{COMPOSE_REPO}/{commit}/{path}")
    with _RECIPE_LOCK:
        _RECIPE_CACHE.setdefault(key, got)
    return got


def service_names(doc):
    return [raw.split("\n")[0].strip().rstrip(":") for raw in service_blocks(compose_yaml(doc))]


def get(url, timeout=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(url), timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, str(e).encode()


# ---------------------------------------------------------------- path spec

def normalized_ref(image):
    """docker-ref normalization — mirrors AuditIndex.normalizedRef exactly."""
    ref = image
    colon = ref.rfind(":")
    if colon > 0 and "/" not in ref[colon:]:
        ref = ref[:colon]
    first = ref.split("/")[0]
    if not ("." in first or ":" in first):
        ref = ("docker.io/" + ref) if "/" in ref else ("docker.io/library/" + ref)
    return ref


# ------------------------------------------------------------ compose parse

def compose_yaml(text):
    """Unwrap the dstack manifest JSON when that is what we were handed."""
    t = text.strip()
    if t.startswith("{") and '"docker_compose_file"' in t:
        try:
            return json.loads(text)["docker_compose_file"]
        except Exception:
            return text
    return text


def anchor_blocks(yaml):
    out, lines = {}, yaml.split("\n")
    for i, line in enumerate(lines):
        if line.lstrip().startswith("#"):
            continue
        m = re.search(r"&([A-Za-z0-9_\-]+)", line)
        if not m:
            continue
        indent = len(line) - len(line.lstrip(" "))
        block, j = [line], i + 1
        while j < len(lines):
            nxt = lines[j]
            if nxt.strip() and (len(nxt) - len(nxt.lstrip(" "))) <= indent:
                break
            block.append(nxt)
            j += 1
        out[m.group(1)] = "\n".join(block)
    return out


def service_blocks(yaml):
    lines = [l for l in yaml.split("\n") if not l.lstrip().startswith("#")]
    blocks, i = [], 0
    while i < len(lines):
        if re.match(r"^\s*services:\s*$", lines[i]):
            base = len(lines[i]) - len(lines[i].lstrip(" "))
            j, child_indent, cur = i + 1, None, None
            while j < len(lines):
                l = lines[j]
                if l.strip():
                    ind = len(l) - len(l.lstrip(" "))
                    if ind <= base:
                        break
                    if child_indent is None:
                        child_indent = ind
                    if ind == child_indent and l.rstrip().endswith(":"):
                        if cur:
                            blocks.append("\n".join(cur))
                        cur = [l]
                    elif cur is not None:
                        cur.append(l)
                elif cur is not None:
                    cur.append(l)
                j += 1
            if cur:
                blocks.append("\n".join(cur))
            i = j
        else:
            i += 1
    return blocks


def expand(block, anchors):
    # Transitive: a service may alias an `x-*` anchor whose body aliases
    # another (`<<: *engine-common` -> `build: *engine-build`). One level
    # missed the `FROM` of every in-enclave build on the GLM-5.3 node.
    text, seen, todo = block, set(), re.findall(r"\*([A-Za-z0-9_\-]+)", block)
    while todo:
        name = todo.pop()
        if name in seen or name not in anchors:
            continue
        seen.add(name)
        text += "\n" + anchors[name]
        todo += re.findall(r"\*([A-Za-z0-9_\-]+)", anchors[name])
    return text


def block_image(block):
    m = re.search(r"^\s*image:\s*[\"']?([^\s\"'#]+)", block, re.M)
    if not m:
        return None
    img = m.group(1)
    d = re.search(r"\$\{[A-Za-z0-9_]+:-([^}]+)\}", img)   # ${VAR:-default}
    return d.group(1) if d else img


# ------------------------------------------------- in-scope classification
# Mirrors PlaintextExposure.swift. Kept deliberately close to the Swift so the
# two can be compared line by line when either changes.

def sig_terminator(b):
    u = b.upper()
    return "OHTTP_ENABLED" in u or "TLS_CERT" in u


def sig_model_server(b):
    l = b.lower()
    return ("launch_server" in l or "--model-path" in l or "vllm serve" in l
            or "vllm/vllm-openai" in l or "lmsysorg/sglang" in l)


def sig_process(b):
    l = b.lower()
    return "docker.sock" in l or "pid: host" in l


def sig_log(b):
    l = b.lower()
    return "/var/lib/docker/containers" in l or "/run/log/journal" in l


def sig_device(b):
    l = b.lower()
    if "privileged: true" in l or "sys_admin" in l:
        return True
    return "runtime: nvidia" in l and ("driver: nvidia" in l or "capabilities: [gpu]" in l or "devices:" in l)


def backend_service_names(yaml, anchors):
    """Containers a terminator forwards decrypted requests to — the data path
    stated by the component holding the plaintext. Catches engines whose image
    name says nothing (the `model-privacy-filter` case)."""
    names = set()
    for raw in service_blocks(yaml):
        b = expand(raw, anchors)
        if not sig_terminator(b):
            continue
        for line in b.split("\n"):
            s = line.strip(" -\"'")
            if not (s.startswith("VLLM_BASE_URL=") or s.startswith("VLLM_BACKEND_URLS=")):
                continue
            for url in s.split("=", 1)[1].split(","):
                h = url.strip(" \"'")
                if "://" in h:
                    h = h.split("://", 1)[1]
                h = h.split(":")[0].split("/")[0]
                if h:
                    names.add(h)
    # One hop is not the whole data path. A terminator may forward to a router
    # that names the engines in its own command, one `<service>:<port>` item
    # each; the engines then serve the model although no terminator names them
    # (2026-12-22, the 1214 machines: pd-router-dsv41 lists eight engines under
    # --prefill/--decode, and they were classed "device-privilege" for their
    # GPU runtime). Follow such items from each backend until nothing is added.
    # Only a bare list item naming a service this file defines counts: a URL in
    # an environment value (a telemetry endpoint) is not followed.
    by_name = {}
    for raw in service_blocks(yaml):
        b = expand(raw, anchors)
        by_name[raw.split("\n")[0].strip().rstrip(":")] = b
        cname = re.search(r"^\s*container_name:\s*[\"']?([^\s\"']+)", b, re.M)
        if cname:
            by_name.setdefault(cname.group(1), b)
    todo = [n for n in names if n in by_name]
    while todo:
        for h in re.findall(r"^\s*-\s*[\"']?([A-Za-z0-9][A-Za-z0-9_.\-]*):\d{2,5}[\"']?\s*$", by_name[todo.pop()], re.M):
            if h in by_name and h not in names:
                names.add(h)
                todo.append(h)
    return names


def manager_declared(doc):
    """Does this measured compose declare something that can start containers
    after the measurement? True when any service runs a compose-manager image
    (manager, launcher or its collector), when any service mounts the Docker
    socket or a directory that holds it, or when the manifest's pre-launch
    script calls docker; None when the document cannot be read well enough to
    say. Only an explicit False lets a machine go without a signed action log
    (see NO LOG EXPECTED). The text `compose-manager` alone is not a
    declaration: the 1214 compose names it in an extra_hosts entry and a log
    filter, and runs none."""
    if doc.strip().startswith("{"):
        try:
            manifest = json.loads(doc, object_pairs_hook=_no_duplicate_keys)
        except Exception:
            return None
        if manifest.get("runner") != "docker-compose" or not isinstance(manifest.get("docker_compose_file"), str):
            return None                   # another runner (a script): the compose text is not what starts things
        if re.search(r"\bdocker\b|compose-manager", str(manifest.get("pre_launch_script") or "")):
            return True
    yaml = compose_yaml(doc)
    blocks = service_blocks(yaml)
    if not blocks or parse_looks_degenerate(yaml, blocks):
        return None
    anchors = anchor_blocks(yaml)
    for raw in blocks:
        b = expand(raw, anchors)
        if "compose-manager" in (block_image(b) or "") or "docker.sock" in b.lower():
            return True
        # the socket by way of its directory, short or long volume syntax
        if re.search(r"^\s*-\s*[\"']?(/|/var|/run|/var/run)/?:", b, re.M) or \
                re.search(r"^\s*(-\s*)?source:\s*[\"']?(/|/var|/run|/var/run)/?[\"']?\s*$", b, re.M):
            return True
    return False


def _no_duplicate_keys(pairs):
    """json object_pairs_hook: a document that states one key twice says two
    things, and which one the machine acted on is not this tool's guess."""
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("a key appears twice")
    return d


def _plain(value, n=12):
    """A value from a report, safe to print on one line of the issue body."""
    return re.sub(r"[^0-9A-Za-z._:/@+-]", "?", str(value))[:n]


def unfixed_images(doc):
    """Service images the measured compose does not fix by itself: a reference
    with `${...}` takes its value from the environment the host supplies, so
    the hash of the file does not say what runs. Where a signed log is read
    this is the log's business; where the measured file is the whole stack it
    is an integrity break."""
    yaml = compose_yaml(doc)
    anchors = anchor_blocks(yaml)
    out = []
    for raw in service_blocks(yaml):
        m = re.search(r"^\s*image:\s*[\"']?([^\s\"'#]+)", expand(raw, anchors), re.M)
        if m and "$" in m.group(1):
            out.append(f"{raw.split(chr(10))[0].strip().rstrip(':')}: {m.group(1)}")
    return out


def parse_looks_degenerate(yaml, blocks):
    """Guard against the dangerous failure direction.

    This file parses compose YAML with an indent-and-regex approximation rather
    than a real YAML library. That is deliberate (see the note at the bottom of
    this file), but it means a compose using YAML this parser mishandles would
    yield too FEW service blocks -- and an in-scope image would be silently
    missed. A false positive is noise; a false negative is an audit tool quietly
    under-reporting, which is worse than no tool.

    So cross-check the structural parse against a dumb independent count of
    `image:` keys. If the block parser found materially fewer services than there
    are images, the parse is not trustworthy and the caller must say so out loud
    rather than return a short list that looks like an answer.
    """
    images = len(re.findall(r"^\s*image:\s*\S", yaml, re.M))
    return images > 0 and len(blocks) < images / 2


def in_scope_images(doc, only=None):
    """-> ({verbatim image ref: role}, [parse warnings]); `only` restricts to those service names"""
    yaml = compose_yaml(doc)
    anchors = anchor_blocks(yaml)
    backends = backend_service_names(yaml, anchors)
    blocks = service_blocks(yaml)
    warnings = []
    if parse_looks_degenerate(yaml, blocks):
        warnings.append(
            f"compose parse looks degenerate: {len(blocks)} service block(s) for "
            f"{len(re.findall(r'^\s*image:\s*\S', yaml, re.M))} image key(s) — "
            f"in-scope images may be MISSING from this run")
    out = {}
    for raw in blocks:
        name = raw.split("\n")[0].strip().rstrip(":")
        if only is not None and name not in only:
            continue                      # named by the file, but not by a running container
        b = expand(raw, anchors)
        img = block_image(b)
        if not img:
            continue
        cname = re.search(r"^\s*container_name:\s*[\"']?([^\s\"']+)", b, re.M)
        is_backend = name in backends or (cname and cname.group(1) in backends)
        if sig_terminator(b):
            role = "e2ee-terminator"
        elif sig_model_server(b) or is_backend:
            role = "model-server"
        elif sig_process(b):
            role = "process-access"
        elif sig_device(b):
            role = "device-privilege"
        elif sig_log(b):
            role = "log-access"
        else:
            continue                      # ciphertext-side: deliberately silent
        # An in-enclave build has no registry identity of its own: the running
        # bytes are `<name>:local`, and its provenance and audit live on the
        # base it builds FROM. Reporting the local name would be permanent
        # noise -- there can never be a page for `sglang-diffusion`. So resolve
        # to the base; if the FROM cannot be parsed, say exactly that rather
        # than inventing an identity.
        if re.search(r"^\s*build:", b, re.M):
            m = re.search(r"FROM\s+(\S+)", b)
            if m:
                out.setdefault(m.group(1), role + " (in-enclave build base)")
            else:
                out.setdefault(f"{name} (in-enclave build, FROM unresolved)", role)
            continue
        out.setdefault(img, role)
    return out, warnings


# --------------------------------------------------------------- the sweep

def services_declaring_model(doc, model):
    """Service names whose block (anchors expanded) sets MODEL_NAME=<model> — the
    proxy that answered an attestation report naming that model."""
    yaml = compose_yaml(doc)
    anchors = anchor_blocks(yaml)
    pat = re.compile(r"^\s*-\s*MODEL_NAME=[\"']?" + re.escape(model) + r"[\"']?\s*$", re.M)
    return [raw.split("\n")[0].strip().rstrip(":") for raw in service_blocks(yaml) if pat.search(expand(raw, anchors))]


def attribute_running(acts, out, alive=()):
    """Which (file, commit, sha) pair created each container that is running now,
    from the signed log alone, newest entry first. Returns (pairs newest-first,
    {(commit, path): yaml text} for the pairs that were fetched); integrity and
    warning notes go to `out`.

    Rules, in order of precedence while walking backwards over the WHOLE log:
      1. an entry naming a service decides that service (up -> attributed to the
         entry's revision; down -> gone) unless a newer entry already decided it;
      2. an entry without a service list is a WHOLE-FILE `compose up` (or down)
         of that file: compose-manager runs `up -d --remove-orphans` under a
         per-model project, so every container of that file whose service name
         is not in the new revision is removed by it, and every service in it is
         re-created from it. Hence, once a whole-file entry for file F has been
         seen, every OLDER entry for F is dead (2026-10-31, gpu02: DEP4x2 re-upped
         whole with the engines renamed dp0..7; the r1/r2 containers of the older
         revision were removed as orphans, and no compose_down ever named them).
    Only whole-file entries need a fetch during the walk (their service names);
    Rule 3: every up runs with --remove-orphans whether or not it names services,
    so ANY up of F at revision R removes F's containers whose service is absent
    from R; the INTERSECTION of the service sets of every newer up of F bounds what
    older entries of F can own (a middle revision that dropped S removed S then,
    even if a later revision re-adds the name without re-creating it), and a
    name filtered out is marked retired so no older entry of another file can
    claim it (gpu13,
    2026-11-04: the 320afade proxy up removed the GLM pair of the 10-27 revision,
    whose service names the file no longer had; GPU capacity confirms it).
    the walk is never cut short — a service omitted because a fetch budget ran
    out would be the overclaim this repo exists to avoid (2026-11-06: an early
    cap hid the still-running rotate-token container). A whole-file entry whose
    file cannot be fetched still kills older entries of its file and is reported
    with services unknown. Reporting then hash-checks up to RUNNING_CAP pairs;
    the rest read "not fetched". Cross-file eviction is undecidable from the
    log and is reported, not applied: whether two files share one compose
    project is unrecorded, so a container of file F's service S is, under the
    default-project reading, removed as an orphan by the FIRST later up of ANY
    other file whose revision does not define the name S (scoped or whole-file:
    rule 3), and under the per-model-project reading it persists. Such a
    service is LEFTOVER / liveness undecidable (2026-11-06, the rotate-token
    reviewer: the bound is the next up of any other file, not only a
    whole-file one; a name the other file also defines is not an orphan).
    `alive`: service names observed alive at sampling time (the proxy that
    answered the attestation report). A later up of another file G whose
    revision lacks an alive service's name demonstrably did NOT evict it, so
    the two files do not share a project: (F_alive, G) is a REFUTED eviction
    and G's ups never count against F_alive's services (gpu13, 2026-11-04:
    sage-pull.yaml was upped whole at 15:30 after the 03:03 small-models
    proxies, which still answered on 11-06 — under the default-project reading
    the whole serving stack would have been "undecidable")."""
    decided, texts, pairs, dead_files, unknown = {}, {}, [], set(), set()
    decided_at = {}        # service -> timestamp of the entry that decided it
    newest_set = {}        # file -> INTERSECTION of the service sets of every newer compose_up of that file (walking backwards)
    for a in reversed([a for a in acts if a.get("action") in ("compose_up", "compose_down")]):
        path, commit, want = a.get("file"), a.get("commit"), (a.get("file_sha256") or "").lower()
        if not path or not commit or path in dead_files:
            continue
        svcs = a.get("services")
        is_up = a["action"] == "compose_up"
        # Rule 3 (2026-11-06, found on gpu13): EVERY `up` runs with --remove-orphans,
        # scoped or not, so any up of file F at revision R removes F's containers
        # whose service name is not in R. Walking backwards, the newest up of F
        # seen so far bounds what any older entry of F can still own.
        if is_up and (commit, path) not in texts:
            st, yb = fetch_recipe(commit, path)
            if st == 200:
                texts[(commit, path)] = yb.decode("utf-8", "replace")
        bound = newest_set.get(path)
        if is_up:
            this_set = set(service_names(texts[(commit, path)])) if (commit, path) in texts else None
            if path not in newest_set:
                newest_set[path] = this_set
            elif newest_set[path] is not None and this_set is not None:
                newest_set[path] = newest_set[path] & this_set   # every newer up removed its own orphans
        if svcs is not None and bound is not None:
            for x in svcs:
                if x not in bound and x not in decided:
                    decided[x] = None                      # removed as an orphan by a newer up of this file: retired, not free for an older entry of another file
            svcs = [x for x in svcs if x in bound]
        if svcs is None:                                   # whole-file entry
            if (commit, path) not in texts:
                st, yb = fetch_recipe(commit, path)
                if st == 200:
                    texts[(commit, path)] = yb.decode("utf-8", "replace")
            if (commit, path) in texts:
                svcs = service_names(texts[(commit, path)])
                if bound is not None:
                    for x in svcs:
                        if x not in bound and x not in decided:
                            decided[x] = None
                    svcs = [x for x in svcs if x in bound]
            else:
                svcs = []
                if is_up:
                    unknown.add((path, commit, want))
                    out["warnings"].append(f"whole-file up {path}@{commit[:12]} could not be fetched — "
                                           f"its services are unknown; reported as unchecked")
            dead_files.add(path)                           # rule 2: older entries of this file are dead
            if is_up and (path, commit, want) not in pairs and (path, commit, want) in unknown:
                pairs.append((path, commit, want))
        for svc in svcs:
            if svc in decided:
                continue
            decided[svc] = (path, commit, want) if is_up else None
            decided_at[svc] = a.get("timestamp") or ""
            if is_up and (path, commit, want) not in pairs:
                pairs.append((path, commit, want))
    # Reporting: hash-check the attributed pairs, newest first, up to the cap.
    checked = 0
    for path, commit, want in pairs:
        if (path, commit, want) in unknown:
            continue
        if checked >= RUNNING_CAP:
            out["warnings"].append(f"{len(pairs) - checked} attributed pair(s) past the cap of {RUNNING_CAP} not fetched "
                                   f"(oldest: {path}@{commit[:12]}); their images are not in this report")
            break
        checked += 1
        if (commit, path) not in texts:
            st, yb = fetch_recipe(commit, path)
            if st != 200:
                out["integrity"].append(f"could not fetch {path}@{commit[:12]} (HTTP {st}) — model layer UNCHECKED")
                continue
            texts[(commit, path)] = yb.decode("utf-8", "replace")
        got = hashlib.sha256(texts[(commit, path)].encode("utf-8")).hexdigest()
        if want and got != want:
            out["integrity"].append(
                f"{path}@{commit[:12]} hashes {got[:12]} but the action log pins {want[:12]} — INTEGRITY BREAK")
    # LEFTOVER / liveness undecidable, per service: the container of service S
    # (created by the entry that decided it) is, under the default-project
    # reading, removed as an orphan by the first LATER up of a DIFFERENT file
    # whose revision does not define S (every up runs --remove-orphans); under
    # the per-model-project reading it persists. The log records no project, so
    # the tool cannot pick (every 10-30 measured page states both readings):
    # such services are reported apart from drift, not silently dropped. A name
    # the other file also defines is not an orphan and stays attributed. An up
    # whose revision could not be fetched counts as evicting (fail closed).
    ups_chrono = [a for a in acts if a.get("action") == "compose_up" and a.get("file") and a.get("commit") and a.get("timestamp")]
    refuted, alive_evidence = set(), {}
    for svc in alive:
        pair = decided.get(svc)
        if not pair:
            continue
        alive_evidence[svc] = f"{pair[0]}@{pair[1][:12]} ({decided_at.get(svc, '')[:19]})"
        for a in ups_chrono:
            if a["file"] == pair[0] or a["timestamp"] <= decided_at.get(svc, ""):
                continue
            txt = texts.get((a["commit"], a["file"]))
            if txt is not None and svc not in set(service_names(txt)):
                refuted.add((pair[0], a["file"]))
    out["alive_evidence"] = alive_evidence
    out["refuted_evictions"] = sorted(f"{f} <- {g}" for f, g in refuted)
    svcs_of, undec_of, evicted_by = {}, {}, {}
    for svc, pair in decided.items():
        if not pair:
            continue
        t0, f0 = decided_at.get(svc, ""), pair[0]
        hit = None
        for a in ups_chrono:
            if a["file"] == f0 or a["timestamp"] <= t0 or (f0, a["file"]) in refuted:
                continue
            txt = texts.get((a["commit"], a["file"]))
            if txt is None or svc not in set(service_names(txt)):
                hit = {"file": a["file"], "commit": a["commit"], "timestamp": a["timestamp"],
                       "why": "revision unfetched" if txt is None else "name not defined in that revision"}
                break
        if hit:
            undec_of.setdefault(pair, set()).add(svc)
            evicted_by[svc] = hit
        else:
            svcs_of.setdefault(pair, set()).add(svc)
    leftover = {pr for pr in undec_of if pr not in svcs_of}       # every attributed service undecidable
    out["leftover"] = sorted(leftover)
    out["services_of"] = {f"{p}@{c}": sorted(v) for (p, c, w), v in svcs_of.items()}
    out["undecidable_of"] = {f"{p}@{c}": {s: evicted_by[s] for s in sorted(v)} for (p, c, w), v in undec_of.items()}
    out["_undec_pairs"] = undec_of
    return pairs, texts, svcs_of


def sample_host(domain):
    nonce = hashlib.sha256(os.urandom(32)).hexdigest()
    st, body = get(f"https://{domain}/v1/attestation/report?nonce={nonce}&signing_algo=ecdsa")
    if st != 200:
        return {"host": domain, "error": f"attestation HTTP {st}"}
    try:
        rep = json.loads(body)
    except Exception:
        # The host answered 200 with something that is not a report. That is
        # not "not serving": it is an answer this tool could not read.
        return safe_analyze(domain, None)
    return safe_analyze(domain, rep)


def sample_gateway(job):
    """Every enclave the GATEWAY lists for one model (LISTED, NOT ANSWERING).

    A host name answers from whichever CVM its load balancer picks, but the
    model's sealed-request key is held by every enclave the gateway lists for
    the model, and the client app checks each of those. On 2026-11-19/20 the
    gateway listed three, then four, enclaves for z-ai/glm-5.3-flash under one
    key while the model's own host name answered from one of them in 24 of 24
    samples; the others ran revisions and images this sweep never saw. Each
    listed entry has the shape of a direct report, so it goes through the same
    analysis. A gateway that does not answer is a coverage warning, not drift:
    the direct samples still stand.
    -> [result dict per listed enclave] or [{"host", "gateway_note"}]"""
    domain, model = job
    nonce = hashlib.sha256(os.urandom(32)).hexdigest()
    st, body = get(f"{GATEWAY}?model={urllib.parse.quote(model, safe='/')}&nonce={nonce}&signing_algo=ecdsa")
    if st != 200:
        return [{"host": domain, "gateway_note": f"gateway list for {model}: HTTP {st} — listed enclaves UNCHECKED"}]
    try:
        entries = json.loads(body).get("model_attestations") or []
    except Exception as e:
        return [{"host": domain, "gateway_note": f"gateway list for {model}: undecodable ({e}) — listed enclaves UNCHECKED"}]
    if not entries:
        return [{"host": domain, "gateway_note": f"gateway list for {model}: empty — listed enclaves UNCHECKED"}]
    listed = [dict(safe_analyze(domain, e), via="gateway") for e in entries if isinstance(e, dict)]
    if len(listed) != len(entries):
        listed.append({"host": domain, "gateway_note": f"gateway list for {model}: {len(entries) - len(listed)} of "
                                                       f"{len(entries)} entries are not objects — those enclaves UNCHECKED"})
    return listed


TDX, SNP, UNKNOWN = "Intel TDX", "AMD SEV-SNP", "unknown"
NOT_CHECKED = ("NOT CHECKED: AMD's signature on the SEV-SNP hardware report, the launch measurement behind the guest OS "
               "hash, and whether a report is fresh (nor the Intel quote): this run compares what each machine states, "
               "it does not prove that hardware said it, or said it today.")
SNP_REPORT_LEN = 1184
MR_CONFIG_PREFIX = b"dstack-mr-config-v3:\x00"


def _compact(b, o):
    """SCALE compact integer at offset o -> (value, next offset)."""
    mode = b[o] & 3
    if mode == 0:
        return b[o] >> 2, o + 1
    if mode == 1:
        return int.from_bytes(b[o:o + 2], "little") >> 2, o + 2
    if mode == 2:
        return int.from_bytes(b[o:o + 4], "little") >> 2, o + 4
    raise ValueError("big-integer length")


def decode_snp_blob(hex_text):
    """dstack_attestation (hex) -> {"report", "mr_config", "report_data", "config"} as bytes.

    Layout as served by dstack 0.6.8 on the SEV-SNP machines (read 2026-12-22):
    00, 03 (the SEV-SNP variant), the hardware report, a certificate list, the
    mr_config string, a runtime-event list, 64 bytes of report data, a config
    string — lengths as SCALE compact integers. Anything else raises: a blob
    this function does not account for byte by byte is not evidence it read."""
    b = bytes.fromhex(hex_text)
    if b[:2] != b"\x00\x03":
        raise ValueError(f"header {b[:2].hex()} is not the SEV-SNP variant 0003")
    n, o = _compact(b, 2)
    if n != SNP_REPORT_LEN:
        raise ValueError(f"hardware report of {n} bytes, expected {SNP_REPORT_LEN}")
    report, o = b[o:o + n], o + n
    certs, o = _compact(b, o)
    if certs:
        raise ValueError("a certificate list this tool does not parse")
    n, o = _compact(b, o)
    mr_config, o = b[o:o + n], o + n
    events, o = _compact(b, o)
    if events:
        raise ValueError("runtime events this tool does not parse")
    report_data, o = b[o:o + 64], o + 64
    n, o = _compact(b, o)
    config, o = b[o:o + n], o + n
    if o != len(b) or len(report) != SNP_REPORT_LEN or len(report_data) != 64:
        raise ValueError("truncated, or trailing bytes after the last field")
    return {"report": report, "mr_config": mr_config, "report_data": report_data, "config": config}


def platform_of(rep):
    """Which evidence shape a report has. Intel TDX: a non-empty intel_quote.
    AMD SEV-SNP: no Intel quote, and either a dstack_attestation or the
    sev_snp_measurement / mr_config pair in vm_config (the checks that follow
    then require all of it). Everything else is unknown."""
    quote = rep.get("intel_quote")
    if isinstance(quote, str) and quote.strip():
        return TDX
    if quote not in (None, ""):
        return UNKNOWN
    vm = (rep.get("info") or {}).get("vm_config")
    try:
        vm = json.loads(vm) if isinstance(vm, str) else vm
    except Exception:
        vm = None
    blob = rep.get("dstack_attestation")
    if (isinstance(blob, str) and blob) or (isinstance(vm, dict) and "sev_snp_measurement" in vm and "mr_config" in vm):
        return SNP
    return UNKNOWN


def snp_evidence(rep, outer):
    """Integrity notes for a SEV-SNP report: [] when the measured compose, the
    guest OS hash and the hardware report agree with one another.

    The chain, each link a byte comparison: sha256(app_compose) ==
    info.compose_hash == tcb_info.compose_hash == mr_config.compose_hash; the
    mr_config string in vm_config is the one inside dstack_attestation; and
    HOST_DATA (report bytes 0xC0..0xDF) == sha256("dstack-mr-config-v3:" 00
    mr_config), hashed over the bytes as served. The guest OS: info, tcb_info
    and vm_config state one os_image_hash and it is sha256(checksum_file).
    NOT done here: AMD's signature over the report, and the recomputation of
    MEASUREMENT that would tie the checksum file to the hardware (NOT_CHECKED)."""
    notes = []
    info = rep.get("info") or {}
    tcb = info.get("tcb_info") or {}
    try:
        vm = info.get("vm_config")
        vm = json.loads(vm) if isinstance(vm, str) else vm
        mr_text = vm["mr_config"]
        mr = json.loads(mr_text, object_pairs_hook=_no_duplicate_keys)
        if not isinstance(mr, dict) or not isinstance(mr_text, str):
            raise ValueError("mr_config is not a JSON object in a string")
    except Exception as e:
        return [f"SEV-SNP: vm_config.mr_config unreadable ({type(e).__name__}) — the compose hash is bound to nothing"]

    want = hashlib.sha256(outer.encode()).hexdigest() if outer else None
    hashes = {"info.compose_hash": info.get("compose_hash"), "tcb_info.compose_hash": tcb.get("compose_hash"),
              "mr_config.compose_hash": mr.get("compose_hash")}
    for name, got in hashes.items():
        if not want or got != want:
            notes.append(f"SEV-SNP: {name} {_plain(got)} is not sha256(app_compose) {_plain(want)} — "
                         f"the manifest is not the measured one")
    if mr.get("version") != 3:
        notes.append(f"SEV-SNP: mr_config version {_plain(mr.get('version'))}, this tool reads version 3")
    for key in ("app_id", "instance_id"):
        if mr.get(key) != info.get(key):
            notes.append(f"SEV-SNP: mr_config.{key} is not info.{key} — the report describes another machine")

    os_hashes = {info.get("os_image_hash"), tcb.get("os_image_hash"), vm.get("os_image_hash")}
    try:
        checksum = base64.b64decode(json.loads(vm["sev_snp_measurement"])["checksum_file"], validate=True)
        os_hashes.add(hashlib.sha256(checksum).hexdigest())
    except Exception as e:
        notes.append(f"SEV-SNP: vm_config.sev_snp_measurement.checksum_file unreadable ({type(e).__name__})")
    if len(os_hashes) != 1 or None in os_hashes:
        notes.append("SEV-SNP: the guest OS hash differs between info, tcb_info, vm_config and "
                     "sha256(checksum_file) — the OS identity is not the stated one")

    blob = rep.get("dstack_attestation")
    if not (isinstance(blob, str) and blob):
        notes.append("SEV-SNP: no hardware report in the answer (dstack_attestation) — the compose hash is bound to nothing")
        return notes
    try:
        ev = decode_snp_blob(blob)
    except Exception as e:
        notes.append(f"SEV-SNP: dstack_attestation unreadable ({type(e).__name__}) — the compose hash is bound to nothing")
        return notes
    report = ev["report"]
    if ev["mr_config"] != mr_text.encode():
        notes.append("SEV-SNP: the mr_config inside dstack_attestation is not vm_config.mr_config")
    if report[0xC0:0xE0] != hashlib.sha256(MR_CONFIG_PREFIX + ev["mr_config"]).digest():
        notes.append("SEV-SNP: HOST_DATA of the hardware report is not the hash of mr_config — "
                     "the compose hash is not the one the hardware report carries")
    if ev["report_data"] != report[0x50:0x90]:
        notes.append("SEV-SNP: report data beside the hardware report differs from the report's own")
    if not 2 <= int.from_bytes(report[0:4], "little") <= 5:
        notes.append(f"SEV-SNP: hardware report version {int.from_bytes(report[0:4], 'little')} (this tool reads 2..5)")
    if int.from_bytes(report[8:16], "little") >> 19 & 1:
        notes.append("SEV-SNP: the guest policy allows debugging — the host can read this machine's memory")
    if int.from_bytes(report[0x30:0x34], "little") != 0:
        notes.append("SEV-SNP: hardware report not requested at VMPL 0")
    return notes


def safe_analyze(domain, rep):
    """analyze_report, with a failure of this tool turned into an integrity
    note for that host. An exception would end the run with Python's exit
    status 1, which the workflow reads as "drift"; "could not read" must read
    as inconclusive."""
    try:
        if not isinstance(rep, dict):
            raise ValueError("not a JSON object")
        return analyze_report(domain, rep)
    except Exception as e:
        info = rep.get("info") if isinstance(rep, dict) else None
        return {"host": domain, "model": None, "images": {}, "compose_hash": None, "os": None, "recipe": None,
                "recipes": [], "manager": None, "warnings": [], "leftover_images": {}, "leftover_recipes": [],
                "leftover": [], "platform": UNKNOWN, "parts_from": "nothing",
                "instance": _plain(info.get("instance_id"), 64) if isinstance(info, dict) and info.get("instance_id") else None,
                "integrity": [f"report could not be analyzed ({type(e).__name__}) — nothing read from this machine"]}


def analyze_report(domain, rep):
    """One attestation report (a host's own, or one entry of the gateway's list) -> result dict."""
    info = rep.get("info") or {}
    tcb = info.get("tcb_info") or {}
    out = {"host": domain, "model": rep.get("model_name"), "images": {},
           "compose_hash": info.get("compose_hash"), "os": info.get("os_image_hash"),
           "recipe": None, "recipes": [], "manager": None, "integrity": [], "warnings": [],
           "leftover_images": {}, "leftover_recipes": [], "leftover": [],
           "platform": platform_of(rep), "parts_from": "signed action log",
           "instance": _plain(info.get("instance_id"), 64) if info.get("instance_id") else None}

    outer = tcb.get("app_compose") or ""
    if not outer:
        out["integrity"].append("report carries no info.tcb_info.app_compose")
    elif hashlib.sha256(outer.encode()).hexdigest() != (info.get("compose_hash") or ""):
        out["integrity"].append("sha256(app_compose) != info.compose_hash — the manifest is not the measured one")
    else:
        imgs, warns = in_scope_images(outer)
        out["images"].update(imgs)
        out["integrity"] += [f"outer compose: {w}" for w in warns]

    if out["platform"] == SNP:
        out["integrity"] += snp_evidence(rep, outer)
    elif out["platform"] == UNKNOWN:
        out["integrity"].append("unrecognized evidence shape: neither an Intel quote nor an AMD SEV-SNP report — "
                                "what this machine runs was NOT established")

    acts = ((rep.get("compose_manager_attestation") or {}).get("actions")) or []

    # The manager that is running vs the one the measurement defaults to.
    started = [a for a in acts if a.get("action") == "compose_manager_started" and a.get("image")]
    default = next((i for i in out["images"] if "compose-manager@" in i and "launcher" not in i), None)
    if started and default:
        running, since = started[-1]["image"], started[-1].get("timestamp", "")
        if running.split("@")[-1] != default.split("@")[-1]:
            out["manager"] = {"measured_default": default, "running": running, "since": since}
            out["images"][running] = "compose-manager (running by boot-path override, not the measured default)"

    ups = [a for a in acts if a.get("action") == "compose_up"]
    if not ups:
        # NO LOG EXPECTED only when the measured compose declares no manager AND
        # the report carries no manager attestation. The first half is read from
        # the compose whose hash was just checked, so a machine that has a
        # manager cannot drop its log and take this branch: its compose still
        # declares one, and a compose that does not is another measured hash.
        out["parts_from"] = "nothing"
        if (outer and not out["integrity"] and out["platform"] in (TDX, SNP)
                and manager_declared(outer) is False and not rep.get("compose_manager_attestation")):
            loose = unfixed_images(outer)
            if loose:
                out["integrity"].append("no signed action log, and the measured compose leaves image(s) to the "
                                        f"host's environment: {'; '.join(loose)[:200]} — what runs is NOT established")
            else:
                out["parts_from"] = "measured compose (declares no manager; no log to read)"
            return out
        out["integrity"].append("no compose_up in the signed action log — model layer UNCHECKED")
        return out

    # Per-service running table, newest entry first (see RUNNING, NOT NAMED).
    # Live evidence: the proxy that answered this report is alive now. Find it
    # by MODEL_NAME in the newest attributed revisions (first pass), then
    # attribute again with that knowledge (second pass refutes evictions).
    pairs, texts, svcs_of = attribute_running(acts, out)
    undec1 = out.pop("_undec_pairs", None) or {}
    alive = []
    for path, commit, want in pairs:                       # newest first; attributed = running or (first-pass) undecidable
        attributed = set(svcs_of.get((path, commit, want)) or ()) | set(undec1.get((path, commit, want)) or ())
        if (commit, path) in texts and out.get("model"):
            alive += [s for s in services_declaring_model(texts[(commit, path)], out["model"]) if s in attributed]
        if alive:
            break
    if not alive:
        out["warnings"].append("serving proxy not identified by MODEL_NAME in the attributed revisions — "
                               "no cross-file eviction is refuted on this CVM")
    out["warnings"], out["integrity"] = list(out["warnings"]), list(out["integrity"])
    pairs, texts, svcs_of = attribute_running(acts, out, alive=alive)
    leftover = set(out.get("leftover") or [])
    undec = out.pop("_undec_pairs", None) or {}            # pair -> undecidable services (tuple keys: never serialized)
    for pr in pairs:
        path, commit, want = pr
        if (commit, path) not in texts:
            continue                                       # past the cap or unfetchable: no image claims
        imgs, warns = in_scope_images(texts[(commit, path)], only=svcs_of.get(pr) or set())
        target = out["leftover_images"] if pr in leftover else out["images"]
        target.update(imgs)
        if undec.get(pr):                                  # undecidable services of a pair that also has running ones
            limgs, _ = in_scope_images(texts[(commit, path)], only=undec[pr])
            out["leftover_images"].update({k: v for k, v in limgs.items() if k not in out["images"]})
        out["integrity"] += [f"recipe {path}@{commit[:12]}: {w}" for w in warns]
    out["recipes"] = [(path, want) for path, commit, want in pairs if (path, commit, want) not in leftover]
    out["leftover_recipes"] = [(path, want) for path, commit, want in pairs if (path, commit, want) in leftover]
    up = ups[-1]
    out["recipe"] = (up.get("file"), (up.get("file_sha256") or "").lower())   # the latest up, as before
    return out


# --------------------------------------------------------------- the diff

def load_acknowledged():
    """Known-open items: reported, but not counted as drift. Without this a
    single permanent gap keeps the check red forever and the signal dies."""
    try:
        with open(os.path.join(REPO_ROOT, "acknowledged.json")) as f:
            return {a["id"]: a for a in json.load(f).get("acknowledged", [])}
    except Exception:
        return {}


def load_index():
    with open(os.path.join(REPO_ROOT, "index.json")) as f:
        return json.load(f)


def audited_image(idx, ref_verbatim):
    m = re.match(r"^([A-Za-z0-9._/\-]+?)(?::[A-Za-z0-9._\-]+)?@sha256:([0-9a-f]{64})$", ref_verbatim)
    if m:
        return m.group(2) in (idx.get("images") or {}).get(normalized_ref(m.group(1)), [])
    nref = normalized_ref(ref_verbatim)
    last = ref_verbatim.split("/")[-1]
    tag = last.split(":")[1] if ":" in last else "latest"
    return tag in (idx.get("tagAudits") or {}).get(nref, [])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--samples", type=int, default=3,
                    help="requests per host; load-balanced hosts serve different CVMs (default 3)")
    ap.add_argument("--json", metavar="PATH", help="also write a machine-readable report")
    ap.add_argument("--no-gateway", action="store_true",
                    help="skip the gateway's per-model enclave lists (direct host samples only)")
    ap.add_argument("--strict-unreachable", action="store_true",
                    help="exit 2 when ANY advertised host is unreachable, not only when all are")
    args = ap.parse_args()

    idx = load_index()
    st, b = get(ENDPOINTS)
    if st != 200:
        print(f"FATAL: endpoint directory HTTP {st} — cannot enumerate the fleet")
        return 2
    eps = json.loads(b)
    eps = eps["endpoints"] if isinstance(eps, dict) else eps
    domains = [e["domain"] for e in eps]

    jobs = [d for d in domains for _ in range(args.samples)]
    with ThreadPoolExecutor(max_workers=10) as ex:
        results = list(ex.map(sample_host, jobs))
        # ...and every enclave the gateway lists for each advertised model (see sample_gateway)
        gw_jobs = [] if args.no_gateway else [(e["domain"], m) for e in eps for m in (e.get("models") or [])]
        gw_notes = []
        for listed in ex.map(sample_gateway, gw_jobs):
            for r in listed:
                (gw_notes if r.get("gateway_note") else results).append(r)

    live_images, live_measured, live_os, live_recipes = defaultdict(set), defaultdict(set), defaultdict(set), defaultdict(set)
    unreachable, integrity, warnings, swaps = defaultdict(set), [], [], {}
    leftover_recipes, leftover_images = defaultdict(set), defaultdict(set)
    machines = {}          # instance id (or host, when the report states none) -> what was read from it
    for r in gw_notes:
        warnings.append((r["host"].split(".")[0], r["gateway_note"]))
    for r in results:
        host = r["host"].split(".")[0]
        if r.get("error"):
            unreachable[host].add(r["error"])
            continue
        m = machines.setdefault(r.get("instance") or f"(no instance id) {host}",
                                {"platforms": set(), "hosts": set(), "models": set(), "parts_from": set(),
                                 "measured": set(), "os": set(), "seen": set(), "images": {}})
        m["platforms"].add(r.get("platform") or UNKNOWN)
        m["hosts"].add(host)
        m["parts_from"].add(r.get("parts_from") or "nothing")
        m["seen"].add("gateway list" if r.get("via") == "gateway" else "direct")
        m["images"].update(r.get("images") or {})
        for key, val in (("models", r.get("model")), ("measured", r.get("compose_hash")), ("os", r.get("os"))):
            if val:
                m[key].add(_plain(val, 80))
        for note in r["integrity"]:
            integrity.append((host, note))
        for note in r.get("warnings") or []:
            if (host, note) not in warnings:      # one line per host, not per sample
                warnings.append((host, note))
        if r.get("manager"):
            swaps.setdefault(json.dumps(r["manager"], sort_keys=True), set()).add(host)
        for pr in r.get("recipes") or []:
            live_recipes[tuple(pr)].add(host)
        for pr in r.get("leftover_recipes") or []:
            leftover_recipes[tuple(pr)].add(host)
        for img, role in (r.get("leftover_images") or {}).items():
            leftover_images[(img, role)].add(host)
        for img, role in r["images"].items():
            live_images[(img, role)].add(host)
        if r["compose_hash"]:
            live_measured[r["compose_hash"]].add(host)
        if r["os"]:
            live_os[r["os"]].add(host)
        if r["recipe"] and not r.get("recipes"):
            live_recipes[r["recipe"]].add(host)

    for iid, m in sorted(machines.items()):
        if len(m["platforms"]) > 1:
            integrity.append((sorted(m["hosts"])[0], f"machine {iid[:12]} answered with more than one evidence shape "
                                                     f"({', '.join(sorted(m['platforms']))})"))
    machine_rows = [{"instance": iid, "platform": " / ".join(sorted(m["platforms"])),
                     "parts_from": "; ".join(sorted(m["parts_from"])), "seen": sorted(m["seen"]),
                     "measured": sorted(m["measured"]), "os": sorted(m["os"]),
                     "hosts": sorted(m["hosts"]), "models": sorted(m["models"]),
                     "images": [{"id": i, "role": role, "page": audited_image(idx, i)} for i, role in sorted(m["images"].items())]}
                    for iid, m in sorted(machines.items(), key=lambda kv: (sorted(kv[1]["platforms"]), sorted(kv[1]["hosts"]), kv[0]))]

    ack = load_acknowledged()
    unaudited, unobserved, broken, known = [], [], [], []

    for (img, role), hosts in sorted(live_images.items()):
        if not audited_image(idx, img):
            entry = {"kind": "image", "id": img, "role": role, "hosts": sorted(hosts)}
            (known if img in ack else unaudited).append(entry)
    for h, hosts in live_measured.items():
        if h not in (idx.get("measured") or []):
            unaudited.append({"kind": "measured", "id": h, "role": "deployment config", "hosts": sorted(hosts)})
    for h, hosts in live_os.items():
        if h not in (idx.get("os") or []):
            unaudited.append({"kind": "os", "id": h, "role": "guest OS", "hosts": sorted(hosts)})
    for (path, sha), hosts in live_recipes.items():
        key = f"{COMPOSE_REPO}/{path}"
        if sha not in (idx.get("manifests") or {}).get(key, []):
            (known if f"{path} {sha}" in ack else unaudited).append(
                {"kind": "recipe", "id": f"{path} {sha}", "role": "model-layer recipe", "hosts": sorted(hosts)})
    # A LEFTOVER revision (attributed by the log, liveness undecidable) with no page is drift too:
    # the client app counts every revision the log leaves running on an enclave that holds the
    # model key (2026-11-20), so "no page" there reads "not everything here has been reviewed".
    # Acknowledged ones stay KNOWN OPEN; leftover IMAGES stay a report, not drift (below).
    have = {u["id"] for u in unaudited}
    for (path, sha), hosts in sorted(leftover_recipes.items()):
        ident = f"{path} {sha}"
        if sha not in (idx.get("manifests") or {}).get(f"{COMPOSE_REPO}/{path}", []) and ident not in ack and ident not in have:
            unaudited.append({"kind": "recipe", "id": ident, "hosts": sorted(hosts),
                              "role": "model-layer recipe (leftover: liveness undecidable)"})

    live_img_ids = {i for i, _ in live_images}
    for ref, digests in (idx.get("images") or {}).items():
        for d in digests:
            if not any(f"@sha256:{d}" in i for i in live_img_ids):
                unobserved.append(f"{ref}@sha256:{d[:12]}")
    for h in (idx.get("measured") or []):
        if h not in live_measured:
            unobserved.append(f"measured {h[:12]}")
    for key, shas in (idx.get("manifests") or {}).items():
        for s in shas:
            if not any(s == sha for _, sha in live_recipes):
                unobserved.append(f"recipe {key.split('/')[-1]} {s[:12]}")

    # index self-consistency: every gated link must have a page, and a verdict
    verdicts = idx.get("verdicts") or {}
    built = [f"images/{r}/sha256-{d}.md" for r, ds in (idx.get("images") or {}).items() for d in ds]
    built += [f"images/{r}/tag-{t}.md" for r, ts in (idx.get("tagAudits") or {}).items() for t in ts]
    built += [f"manifests/{(k[:-5] if k.endswith('.yaml') else k)}/sha256-{s}.md"
              for k, ss in (idx.get("manifests") or {}).items() for s in ss]
    built += [f"manifests/measured/sha256-{m}.md" for m in (idx.get("measured") or [])]
    built += [f"os/sha256-{o}.md" for o in (idx.get("os") or [])]
    for p in built:
        if not os.path.exists(os.path.join(REPO_ROOT, p)):
            broken.append(f"index gates a link with no page on disk: {p}")
        elif p not in verdicts:
            broken.append(f"page has no verdict recorded (client must fall back to neutral copy): {p}")

    # ---- report
    W = 78
    print("=" * W)
    print(f"fleet drift — {len(domains)} hosts advertised, {args.samples} sample(s) each")
    print("=" * W)
    print(f"\nMACHINES — platform, and where the parts were read from  ({len(machine_rows)})")
    for m in machine_rows or [None]:
        if m is None:
            print("  none answered")
            continue
        print(f"  {m['instance'][:12]:<12}  {m['platform']:<11}  measured {', '.join(x[:8] for x in m['measured']) or '?'}"
              f"  os {', '.join(x[:8] for x in m['os']) or '?'}  — parts from: {m['parts_from']}")
        more = f" (+{len(m['hosts']) - 6} more)" if len(m["hosts"]) > 6 else ""
        print(f"{'':16}{', '.join(m['hosts'][:6])}{more}"
              f"  [{' + '.join(m['seen'])}]")
    print(f"\n{NOT_CHECKED}")
    if unreachable:
        print("\nADVERTISED BUT NOT SERVING (not a coverage gap):")
        for h, errs in sorted(unreachable.items()):
            print(f"  {h}: {sorted(errs)[0]}")
    if integrity:
        print("\n!! INTEGRITY — nothing may be concluded about these hosts:")
        for h, note in integrity:
            print(f"  {h}: {note}")
    if swaps:
        print("\nRUNNING COMPOSE-MANAGER IS NOT THE MEASURED DEFAULT (boot-path override):")
        for key, hosts in sorted(swaps.items()):
            m = json.loads(key)
            print(f"  {m['running'].split('@')[-1][7:19]} running since {m['since'][:19]}Z, measured default "
                  f"{m['measured_default'].split('@')[-1][7:19]} — on {', '.join(sorted(hosts))}")
    if warnings:
        print("\nWARN (coverage, not drift):")
        for h, note in warnings:
            print(f"  {h}: {note}")
    lo = [(("image", i, r), h) for (i, r), h in sorted(leftover_images.items()) if not audited_image(idx, i)]
    lo += [(("recipe", f"{p} {s}", "model-layer recipe"), h) for (p, s), h in sorted(leftover_recipes.items())
           if s not in (idx.get("manifests") or {}).get(f"{COMPOSE_REPO}/{p}", [])]
    # An acknowledged leftover (the maintainer's word, acknowledged.json) is a known-open
    # backlog entry, listed under KNOWN OPEN rather than re-reported every run.
    for (kind, ident, role), hosts in [(x, h) for x, h in lo if x[1] in ack]:
        known.append({"kind": kind, "id": ident, "role": role, "hosts": sorted(hosts), "liveness": "undecidable"})
    lo = [(x, h) for x, h in lo if x[1] not in ack]
    lo = [(x, h) for x, h in lo if x[1] not in {u["id"] for u in unaudited}]   # leftover recipes are listed as UNAUDITED
    if lo:
        print(f"\nLEFTOVER — attributed by the log, no page, liveness UNDECIDABLE  ({len(lo)})")
        print("  (a later up of ANOTHER file does not define the name; the per-deploy compose project is")
        print("   unrecorded, so that up either evicted the container as an orphan or left it running)")
        for (kind, ident, role), hosts in lo:
            print(f"  [{kind:<8}] {role:<26} {ident[:64]}")
            print(f"{'':14}on {len(hosts)} host(s): {', '.join(sorted(hosts)[:6])}")
    print(f"\nUNAUDITED — in scope, running, no page  ({len(unaudited)})")
    for u in unaudited or [None]:
        if u is None:
            print("  none")
            continue
        hosts = sorted(u["hosts"])
        # Cap the line, but say so — a bare [:6] under a count of 7 reads as a
        # bug in the counter. The full list is always in --json.
        more = f" (+{len(hosts) - 6} more)" if len(hosts) > 6 else ""
        print(f"  [{u['kind']:<8}] {u['role']:<26} {u['id'][:64]}")
        print(f"{'':14}on {len(hosts)} host(s): {', '.join(hosts[:6])}{more}")
    if known:
        print(f"\nKNOWN OPEN — acknowledged, not counted as drift  ({len(known)})")
        for k in known:
            print(f"  [{k['kind']:<8}] {k['role']:<26} {k['id'][:64]}")
            print(f"{'':14}since {ack[k['id']].get('since','?')} — {ack[k['id']].get('reason','')[:96]}")
    print(f"\nUNOBSERVED — page exists, not seen live  ({len(unobserved)})")
    print("  none" if not unobserved else "  " + "\n  ".join(sorted(unobserved)))
    print(f"\nINDEX INTEGRITY  ({len(broken)})")
    print("  ok" if not broken else "  " + "\n  ".join(broken))

    if args.json:
        with open(args.json, "w") as f:
            json.dump({"hosts": len(domains), "samples": args.samples,
                       "machines": machine_rows, "not_checked": NOT_CHECKED,
                       "unreachable": {k: sorted(v) for k, v in unreachable.items()},
                       "integrity": [{"host": h, "note": n} for h, n in integrity],
                       "warnings": [{"host": h, "note": n} for h, n in warnings],
                       "manager_swaps": [dict(json.loads(k), hosts=sorted(v)) for k, v in sorted(swaps.items())],
                       "leftover": [{"kind": k, "id": i, "role": r, "hosts": sorted(h)} for (k, i, r), h in lo],
                       "unaudited": unaudited, "known_open": known,
                       "unobserved": sorted(unobserved),
                       "broken": broken}, f, indent=2)

    if integrity or broken or len(unreachable) == len(domains):
        return 2
    if unreachable and args.strict_unreachable:
        return 2
    return 1 if unaudited else 0


if __name__ == "__main__":
    # A failure of the tool itself must not leave with Python's status 1: the
    # workflow reads 1 as "drift found". Could not tell is 2.
    try:
        code = main()
    except Exception:
        traceback.print_exc(file=sys.stdout)
        print("\nFATAL: the check itself failed — nothing may be concluded from this run")
        code = 2
    sys.exit(code)


# ---------------------------------------------------------------------------
# WHY THIS IS PYTHON, AND WHY IT DOES NOT USE A REAL YAML PARSER
#
# The obvious objection: a proper YAML library (or Go with gopkg.in/yaml.v3)
# would parse these composes correctly, and this file approximates YAML with
# indentation rules and regexes. That objection is right about YAML and wrong
# about the job.
#
# What this check must answer is not "what does this compose mean" but "what
# would the teemoon app conclude from this compose". The app classifies scope in
# PlaintextExposure.swift using exactly this approximation: textual anchor
# expansion, indent-delimited service blocks, regex signals. If this checker used
# a real YAML parser it would be MORE correct and LESS useful -- it would diverge
# from the client whose behaviour it exists to verify, and report in-scope images
# the app renders untagged, or miss ones it tags. Fidelity to the app is the
# requirement; YAML correctness is not.
#
# Two secondary reasons to stay on stdlib Python:
#   - Zero dependencies. This is an audit repo; its own tooling having a supply
#     chain would be a poor look, and a CI job that installs nothing cannot be
#     compromised through what it installs. Neither PyYAML nor a Go module tree
#     is free here.
#   - The likely growth direction is the checks Fable proposed in the 2026-08-03
#     method review: route/auth conformance, redaction conformance, repr
#     conformance. Those parse Python ASTs, which is native here and awkward in
#     Go.
#
# The real risk of the approximation is silent under-reporting, and that is what
# `parse_looks_degenerate` is for: it fails loud rather than returning a short
# list that looks like an answer.
#
# If PlaintextExposure.swift is ever rewritten against a real YAML parser, this
# file should follow it -- and at that point Go would be a reasonable choice.
