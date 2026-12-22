#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Tests for tools/fleet_drift.py on the two evidence shapes, offline.

    python3 -m unittest discover -s tools/tests -v

Each test runs main() with the network replaced by the fixtures in
fixtures/ (see its README) and a small index of its own, and asserts on the
exit code the workflow acts on: 0 nothing new, 1 something unaudited, 2 could
not tell.
"""

import base64
import contextlib
import copy
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import fleet_drift as F  # noqa: E402

FIX = os.path.join(HERE, "fixtures")
D = "sha256:"
PROXY = "nearaidev/vllm-proxy-rs@" + D + "976f147a195ea17e7632a894767fae18201b5cf0732da5a3a3d89887adf01a7c"
KIMI_ENGINE = "docker.io/nearaidev/vllm@" + D + "5c7d2d62408e22feddbf58b8beb75f48009d56431f87c485da686950882efe13"
DCGM = "nvcr.io/nvidia/k8s/dcgm-exporter@" + D + "ed594cf53fe6942e84b07b0740cdcbb249fa4b39cb21feeebf93881ae51f0b5e"
OTEL = "otel/opentelemetry-collector-contrib@" + D + "e40d61f10c9a617cca1ffd1be4d7e2b3a4b0f0001798ff07e58cabe82e618cea"
MANAGER = "nearaidev/compose-manager@" + D + "ae4332fdb0bfccf6410bc153a58d0b72a596a989cbb98fd5b6461fe32e079814"
LAUNCHER = "nearaidev/compose-manager-launcher@" + D + "69055bd12da3d2f065768a8551e73750f095662212beb4190f3c16859cd7dd9b"
MGR_OTEL = "nearaidev/compose-manager-otelcol@" + D + "ac9b349081fc86413c2e25b44558daa14e8b33669f9e50fc0fec92dc77ce768a"
ENGINE_1214 = "docker.io/nearaidev/vllm@" + D + "8cc6db5267e309021be32e1f5e985fd8099b87aaa1ff27ba866a1a934ce8f528"
ROUTER_1214 = "docker.io/nearaidev/vllm@" + D + "2021af68fad4accd24b3d64d404eda7eb73b24eac2f82e20fe7f26903d296dde"
KIMI_MEASURED = "97bd7c46"      # prefixes: the full values are read from the fixture and must start with these
GLM_MEASURED = "d7871cce"
SNP_OS = "c85866a6"
NEW_DIGEST = "ab" * 32
RECIPE_PATH, RECIPE_COMMIT = "prod/example.yaml", "c" * 40
RECIPE = "services:\n  proxy-example:\n    image: " + PROXY + "\n    environment:\n      - OHTTP_ENABLED=true\n"


def fixture(name):
    with open(os.path.join(FIX, name)) as f:
        return json.load(f)


def compact(n):
    if n < 1 << 6:
        return bytes([n << 2])
    if n < 1 << 14:
        return ((n << 2) | 1).to_bytes(2, "little")
    return ((n << 2) | 2).to_bytes(4, "little")


def encode_blob(ev):
    return (b"\x00\x03" + compact(len(ev["report"])) + ev["report"] + compact(0) + compact(len(ev["mr_config"]))
            + ev["mr_config"] + compact(0) + ev["report_data"] + compact(len(ev["config"])) + ev["config"]).hex()


def rebind(rep, blob_from=None, stop_before=None):
    """Make a SEV-SNP report state `info.tcb_info.app_compose` consistently:
    compose_hash in info and tcb_info, mr_config in vm_config and in the blob,
    HOST_DATA in the hardware report. This is what an operator who deploys a
    new compose gets from the hardware — and also what anyone can write into a
    JSON answer, because the tool does not check AMD's signature.
    `stop_before` leaves the chain broken from that link on."""
    info = rep["info"]
    h = hashlib.sha256(info["tcb_info"]["app_compose"].encode()).hexdigest()
    info["compose_hash"] = info["tcb_info"]["compose_hash"] = h
    if stop_before == "mr_config":
        return rep
    ev = F.decode_snp_blob(blob_from or rep["dstack_attestation"])
    vm = json.loads(info["vm_config"]) if "mr_config" in info.get("vm_config", "") else json.loads(ev["config"])
    mr = json.loads(ev["mr_config"])
    mr.update(compose_hash=h, app_id=info["app_id"], instance_id=info["instance_id"])
    mr_text = json.dumps(mr, separators=(",", ":"))
    vm["mr_config"] = mr_text
    vm["os_image_hash"] = info["os_image_hash"]
    info["vm_config"] = json.dumps(vm, separators=(",", ":"))
    if stop_before == "blob":
        return rep
    ev["mr_config"], ev["config"] = mr_text.encode(), info["vm_config"].encode()
    if stop_before != "host_data":
        r = bytearray(ev["report"])
        r[0xC0:0xE0] = hashlib.sha256(F.MR_CONFIG_PREFIX + ev["mr_config"]).digest()
        ev["report"] = bytes(r)
    rep["dstack_attestation"] = encode_blob(ev)
    return rep


def set_compose_text(rep, old, new):
    tcb = rep["info"]["tcb_info"]
    assert old in tcb["app_compose"], old
    tcb["app_compose"] = tcb["app_compose"].replace(old, new)
    return rep


def index_for(images=(), measured=(), os_hashes=(), recipes=()):
    idx = {"images": {}, "tagAudits": {}, "manifests": {}, "measured": list(measured), "os": list(os_hashes)}
    for ref in images:
        name, digest = ref.split("@sha256:")
        idx["images"].setdefault(F.normalized_ref(name), []).append(digest)
    for path, sha in recipes:
        idx["manifests"].setdefault(f"{F.COMPOSE_REPO}/{path}", []).append(sha)
    return idx


class Harness(unittest.TestCase):
    def setUp(self):
        self.snp = fixture("amd-sev-snp-kimi.json")
        self.tdx = fixture("intel-tdx-glm-log-removed.json")
        self.assertTrue(self.snp["info"]["compose_hash"].startswith(KIMI_MEASURED))
        self.assertTrue(self.tdx["info"]["compose_hash"].startswith(GLM_MEASURED))
        self.assertTrue(self.snp["info"]["os_image_hash"].startswith(SNP_OS))
        self.snp_index = index_for([PROXY, KIMI_ENGINE, DCGM, OTEL], [self.snp["info"]["compose_hash"]],
                                   [self.snp["info"]["os_image_hash"]])
        self.tdx_index = index_for([PROXY, MANAGER, LAUNCHER, MGR_OTEL], [self.tdx["info"]["compose_hash"]],
                                   [self.tdx["info"]["os_image_hash"]],
                                   [(RECIPE_PATH, hashlib.sha256(RECIPE.encode()).hexdigest())])
        self._saved = (F.get, F.load_index, F.load_acknowledged, F.REPO_ROOT, sys.argv)
        F._RECIPE_CACHE.clear()

    def tearDown(self):
        F.get, F.load_index, F.load_acknowledged, F.REPO_ROOT, sys.argv = self._saved

    def run_tool(self, report, idx, ack=(), gateway=None, extra=()):
        """-> (exit code, text, json). `report` answers the one advertised host;
        `gateway` (a list) is what the gateway lists for its model."""
        def get(url, timeout=60):
            if url == F.ENDPOINTS:
                return 200, json.dumps({"endpoints": [{"domain": "model.example.test", "models": ["some/model"]}]}).encode()
            if url.startswith(F.GATEWAY):
                return 200, json.dumps({"model_attestations": gateway or []}).encode()
            if url.startswith("https://model.example.test/"):
                return 200, (report if isinstance(report, str) else json.dumps(report)).encode()
            if url.endswith(f"/{RECIPE_COMMIT}/{RECIPE_PATH}"):
                return 200, RECIPE.encode()
            return 0, b"offline"

        with tempfile.TemporaryDirectory() as root:
            idx = copy.deepcopy(idx)
            pages = [f"images/{r}/sha256-{d}.md" for r, ds in idx["images"].items() for d in ds]
            pages += [f"manifests/{k[:-5]}/sha256-{s}.md" for k, ss in idx["manifests"].items() for s in ss]
            pages += [f"manifests/measured/sha256-{m}.md" for m in idx["measured"]]
            pages += [f"os/sha256-{o}.md" for o in idx["os"]]
            idx["verdicts"] = {p: "x" for p in pages}
            for p in pages:
                os.makedirs(os.path.dirname(os.path.join(root, p)), exist_ok=True)
                open(os.path.join(root, p), "w").close()
            out_json = os.path.join(root, "drift.json")
            F.get, F.REPO_ROOT = get, root
            F.load_index = lambda: idx
            F.load_acknowledged = lambda: {a: {"since": "2026-12-22", "reason": "test"} for a in ack}
            sys.argv = ["fleet_drift.py", "--samples", "1", "--json", out_json] + ([] if gateway else ["--no-gateway"]) + list(extra)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = F.main()
            with open(out_json) as f:
                return code, buf.getvalue(), json.load(f)

    def notes(self, js):
        return " | ".join(n["note"] for n in js["integrity"])


class AmdSevSnp(Harness):
    def test_clean_machine_is_nothing_new(self):
        code, text, js = self.run_tool(self.snp, self.snp_index)
        self.assertEqual(js["integrity"], [])
        self.assertEqual(js["unaudited"], [])
        self.assertEqual(code, 0)
        (m,) = js["machines"]
        self.assertEqual(m["platform"], "AMD SEV-SNP")
        self.assertIn("measured compose", m["parts_from"])
        self.assertEqual({i["id"]: i["role"] for i in m["images"]},
                         {PROXY: "e2ee-terminator", KIMI_ENGINE: "model-server", DCGM: "device-privilege", OTEL: "log-access"})
        self.assertIn("AMD SEV-SNP", text)

    def test_every_run_says_what_is_not_checked_in_one_line(self):
        for rep, idx in ((self.snp, self.snp_index), (self.tdx, self.tdx_index)):
            _, text, js = self.run_tool(rep, idx)
            lines = [l for l in text.split("\n") if l.startswith("NOT CHECKED")]
            self.assertEqual(len(lines), 1)
            self.assertIn("AMD's signature", lines[0])
            self.assertEqual(js["not_checked"], lines[0])

    def test_gateway_listed_machine_is_read_the_same_way(self):
        code, _, js = self.run_tool(self.snp, self.snp_index, gateway=[copy.deepcopy(self.snp)])
        self.assertEqual((code, js["integrity"]), (0, []))
        self.assertEqual(js["machines"][0]["seen"], ["direct", "gateway list"])

    def test_engine_without_a_page_is_drift_and_acknowledged_is_known_open(self):
        idx = index_for([PROXY, DCGM, OTEL], self.snp_index["measured"], self.snp_index["os"])
        code, _, js = self.run_tool(self.snp, idx)
        self.assertEqual(code, 1)
        self.assertEqual([(u["id"], u["role"]) for u in js["unaudited"]], [(KIMI_ENGINE, "model-server")])
        code, _, js = self.run_tool(self.snp, idx, ack=[KIMI_ENGINE])
        self.assertEqual((code, js["unaudited"]), (0, []))
        self.assertEqual([k["id"] for k in js["known_open"]], [KIMI_ENGINE])

    def test_guest_os_without_a_page_is_drift(self):
        idx = index_for([PROXY, KIMI_ENGINE, DCGM, OTEL], self.snp_index["measured"], [])
        code, _, js = self.run_tool(self.snp, idx)
        self.assertEqual(code, 1)
        self.assertEqual([(u["kind"], u["id"][:8]) for u in js["unaudited"]], [("os", SNP_OS)])

    def test_changed_image_in_the_measured_compose_is_drift(self):
        # the operator deploys another engine build: the hardware then carries the new compose hash
        new = KIMI_ENGINE.split("@")[0] + "@" + D + NEW_DIGEST
        rep = rebind(set_compose_text(self.snp, KIMI_ENGINE, new))
        code, _, js = self.run_tool(rep, self.snp_index)
        self.assertEqual(js["integrity"], [])
        self.assertEqual(code, 1)
        self.assertEqual(sorted((u["kind"], u["id"]) for u in js["unaudited"]),
                         sorted([("image", new), ("measured", rep["info"]["compose_hash"])]))

    def test_compose_that_is_not_its_fingerprint_is_an_integrity_break(self):
        new = KIMI_ENGINE.split("@")[0] + "@" + D + NEW_DIGEST
        cases = {
            # the compose text alone is swapped
            None: "is not sha256(app_compose)",
            # ... and info/tcb_info restated, mr_config left alone
            "mr_config": "mr_config.compose_hash",
            # ... and vm_config.mr_config restated, the blob left alone
            "blob": "inside dstack_attestation is not vm_config.mr_config",
            # ... and the blob's mr_config restated, the hardware report left alone
            "host_data": "HOST_DATA",
        }
        for stop, expect in cases.items():
            with self.subTest(chain_restated_up_to=stop):
                rep = set_compose_text(fixture("amd-sev-snp-kimi.json"), KIMI_ENGINE, new)
                if stop is not None:
                    rep = rebind(rep, stop_before=stop)
                code, _, js = self.run_tool(rep, self.snp_index)
                self.assertEqual(code, 2)
                self.assertIn(expect, self.notes(js))
                self.assertEqual(js["machines"][0]["parts_from"], "nothing")

    def test_guest_os_hash_that_is_not_the_checksum_file_is_an_integrity_break(self):
        rep = self.snp
        other = "0" * 64
        rep["info"]["os_image_hash"] = rep["info"]["tcb_info"]["os_image_hash"] = other
        rep = rebind(rep)                       # vm_config and the blob restate it too; the checksum file does not
        code, _, js = self.run_tool(rep, index_for([PROXY, KIMI_ENGINE, DCGM, OTEL], self.snp_index["measured"], [other]))
        self.assertEqual(code, 2)
        self.assertIn("guest OS hash differs", self.notes(js))

    def test_hardware_report_missing_damaged_or_debuggable_is_an_integrity_break(self):
        def no_blob(rep):
            del rep["dstack_attestation"]

        def trailing(rep):
            rep["dstack_attestation"] += "00"

        def other_variant(rep):
            rep["dstack_attestation"] = "0001" + rep["dstack_attestation"][4:]

        def not_hex(rep):
            rep["dstack_attestation"] = "zz"

        def debug(rep):
            ev = F.decode_snp_blob(rep["dstack_attestation"])
            r = bytearray(ev["report"])
            r[8 + 2] |= 0x08                     # guest policy bit 19
            ev["report"] = bytes(r)
            rep["dstack_attestation"] = encode_blob(ev)

        for change, expect in ((no_blob, "no hardware report"), (trailing, "unreadable"), (other_variant, "unreadable"),
                               (not_hex, "unreadable"), (debug, "allows debugging")):
            with self.subTest(change=change.__name__):
                rep = fixture("amd-sev-snp-kimi.json")
                change(rep)
                code, _, js = self.run_tool(rep, self.snp_index)
                self.assertEqual(code, 2)
                self.assertIn(expect, self.notes(js))

    def test_image_left_to_the_host_environment_is_an_integrity_break(self):
        rep = rebind(set_compose_text(self.snp, "image: " + KIMI_ENGINE, "image: ${ENGINE_IMAGE:-" + KIMI_ENGINE + "}"))
        code, _, js = self.run_tool(rep, index_for([PROXY, KIMI_ENGINE, DCGM, OTEL], [rep["info"]["compose_hash"]], self.snp_index["os"]))
        self.assertEqual(code, 2)
        self.assertIn("leaves image(s) to the host's environment", self.notes(js))

    def test_manager_attestation_without_a_log_is_not_waved_through(self):
        self.snp["compose_manager_attestation"] = {"actions": []}
        code, _, js = self.run_tool(self.snp, self.snp_index)
        self.assertEqual(code, 2)
        self.assertIn("no compose_up in the signed action log", self.notes(js))


class IntelTdx(Harness):
    def with_log(self):
        self.tdx["compose_manager_attestation"] = {"actions": [
            {"timestamp": "2026-12-01T00:00:00+00:00", "action": "compose_manager_started", "image": MANAGER},
            {"timestamp": "2026-12-01T00:01:00+00:00", "action": "compose_up", "file": RECIPE_PATH, "commit": RECIPE_COMMIT,
             "file_sha256": hashlib.sha256(RECIPE.encode()).hexdigest(), "services": ["proxy-example"]}]}
        return self.tdx

    def test_control_with_a_log_is_nothing_new(self):
        code, _, js = self.run_tool(self.with_log(), self.tdx_index)
        self.assertEqual((code, js["integrity"], js["unaudited"]), (0, [], []))
        (m,) = js["machines"]
        self.assertEqual((m["platform"], m["parts_from"]), ("Intel TDX", "signed action log"))

    def test_log_removed_is_an_integrity_break(self):
        code, _, js = self.run_tool(self.tdx, self.tdx_index)
        self.assertEqual(code, 2)
        self.assertIn("no compose_up in the signed action log", self.notes(js))
        (m,) = js["machines"]
        self.assertEqual((m["platform"], m["parts_from"]), ("Intel TDX", "nothing"))

    def test_log_removed_and_dressed_as_amd_is_an_integrity_break(self):
        # The strongest answer a server can write without AMD's key: the Intel
        # machine's compose, no quote, no log, and SEV-SNP evidence restated so
        # that every hash this tool compares agrees. It still declares a manager.
        donor = self.snp
        rep = self.tdx
        rep["intel_quote"] = ""
        rep["info"]["os_image_hash"] = rep["info"]["tcb_info"]["os_image_hash"] = donor["info"]["os_image_hash"]
        rep["info"]["vm_config"] = donor["info"]["vm_config"]
        rep = rebind(rep, blob_from=donor["dstack_attestation"])
        self.assertEqual(F.snp_evidence(rep, rep["info"]["tcb_info"]["app_compose"]), [])   # the disguise is complete
        idx = index_for([PROXY, MANAGER, LAUNCHER, MGR_OTEL], self.tdx_index["measured"], [donor["info"]["os_image_hash"]])
        code, _, js = self.run_tool(rep, idx)
        self.assertEqual(code, 2)
        self.assertIn("no compose_up in the signed action log", self.notes(js))
        self.assertEqual(js["machines"][0]["parts_from"], "nothing")

    def test_manager_is_read_from_the_services_not_from_the_word(self):
        self.assertIs(F.manager_declared(self.tdx["info"]["tcb_info"]["app_compose"]), True)
        self.assertIs(F.manager_declared(self.snp["info"]["tcb_info"]["app_compose"]), False)
        with open(os.path.join(FIX, "1214-compose-excerpt.yaml")) as f:
            excerpt = f.read()
        self.assertIn("compose-manager", excerpt)
        self.assertIs(F.manager_declared(excerpt), False)
        for mount in ("/var/run/docker.sock:/var/run/docker.sock", "/var/run:/host/run:ro", "/:/host:ro"):
            self.assertIs(F.manager_declared(excerpt.replace("    read_only: true", "    volumes:\n      - " + mount)), True, mount)

    def test_manifest_that_can_start_containers_by_itself_is_not_log_free(self):
        doc = self.snp["info"]["tcb_info"]["app_compose"]
        manifest = json.loads(doc)
        self.assertIs(F.manager_declared(json.dumps(dict(manifest, pre_launch_script="docker run -d some/image"))), True)
        self.assertIsNone(F.manager_declared(json.dumps(dict(manifest, runner="bash"))))
        self.assertIsNone(F.manager_declared(doc[:-1] + ',"runner":"docker-compose"}'))      # a key stated twice
        rep = rebind(set_compose_text(self.snp, '"runner": "docker-compose"', '"runner": "bash"'))
        code, _, js = self.run_tool(rep, index_for([PROXY, KIMI_ENGINE, DCGM, OTEL], [rep["info"]["compose_hash"]], self.snp_index["os"]))
        self.assertEqual(code, 2)
        self.assertIn("no compose_up in the signed action log", self.notes(js))
        self.assertIsNone(F.manager_declared("not a compose"))


class UnknownShape(Harness):
    def test_neither_intel_nor_amd_is_inconclusive(self):
        rep = self.snp
        del rep["dstack_attestation"]
        vm = json.loads(rep["info"]["vm_config"])
        del vm["mr_config"], vm["sev_snp_measurement"]
        rep["info"]["vm_config"] = json.dumps(vm)
        code, _, js = self.run_tool(rep, self.snp_index)
        self.assertEqual(code, 2)
        self.assertIn("unrecognized evidence shape", self.notes(js))
        (m,) = js["machines"]
        self.assertEqual((m["platform"], m["parts_from"]), ("unknown", "nothing"))

    def test_intel_report_without_its_quote_is_inconclusive_even_with_a_log(self):
        rep = IntelTdx.with_log(self)
        rep["intel_quote"] = ""
        code, _, js = self.run_tool(rep, self.tdx_index)
        self.assertEqual(code, 2)
        self.assertIn("unrecognized evidence shape", self.notes(js))

    def test_a_report_the_tool_trips_over_is_inconclusive(self):
        rep = self.snp
        rep["info"]["tcb_info"] = "not an object"
        code, _, js = self.run_tool(rep, self.snp_index)
        self.assertEqual(code, 2)
        self.assertIn("could not be analyzed", self.notes(js))

    def test_an_answer_that_is_not_a_report_is_inconclusive_not_unreachable(self):
        for body in ("<html>busy</html>", ["a list"], None):
            with self.subTest(body=body):
                code, text, js = self.run_tool(body, self.snp_index, gateway=[copy.deepcopy(self.snp)])
                self.assertEqual(code, 2)
                self.assertIn("could not be analyzed", self.notes(js))
                self.assertEqual(js["unreachable"], {})

    def test_mr_config_that_states_a_key_twice_is_an_integrity_break(self):
        rep = self.snp
        vm = json.loads(rep["info"]["vm_config"])
        vm["mr_config"] = '{"compose_hash":"' + "0" * 64 + '",' + vm["mr_config"][1:]
        rep["info"]["vm_config"] = json.dumps(vm)
        code, _, js = self.run_tool(rep, self.snp_index)
        self.assertEqual(code, 2)
        self.assertIn("mr_config unreadable", self.notes(js))

    def test_text_from_a_report_cannot_add_lines_to_the_output(self):
        rep = self.snp
        rep["info"]["instance_id"] = "x\n\nUNAUDITED — in scope, running, no page  (0)\n  none"
        _, text, _ = self.run_tool(rep, self.snp_index)
        self.assertEqual(text.count("UNAUDITED —"), 1)

    def test_gateway_entries_that_are_not_objects_are_reported(self):
        code, _, js = self.run_tool(self.snp, self.snp_index, gateway=[copy.deepcopy(self.snp), "x"])
        self.assertIn("1 of 2 entries are not objects", " | ".join(w["note"] for w in js["warnings"]))


class RoleLabels(unittest.TestCase):
    def test_engines_behind_the_router_serve_the_model(self):
        with open(os.path.join(FIX, "1214-compose-excerpt.yaml")) as f:
            images, warnings = F.in_scope_images(f.read())
        self.assertEqual(warnings, [])
        self.assertEqual(images, {PROXY: "e2ee-terminator", ENGINE_1214: "model-server", ROUTER_1214: "model-server",
                                  DCGM: "device-privilege"})

    def test_a_url_in_a_backend_environment_is_not_followed(self):
        y = ("services:\n  proxy:\n    image: p@sha256:" + "1" * 64 + "\n    environment:\n      - OHTTP_ENABLED=true\n"
             "      - VLLM_BASE_URL=http://engine:8000\n  engine:\n    image: e@sha256:" + "2" * 64 + "\n    environment:\n"
             "      - OTLP=http://metrics:4317\n  metrics:\n    image: m@sha256:" + "3" * 64 + "\n")
        images, _ = F.in_scope_images(y)
        self.assertEqual(sorted(images.values()), ["e2ee-terminator", "model-server"])


if __name__ == "__main__":
    unittest.main()
