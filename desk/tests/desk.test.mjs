import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { DeskCore } from "../core.js";
import { registerActions } from "../site-actions.js";

const here = new URL("../", import.meta.url);
DeskCore.useData(JSON.parse(fs.readFileSync(new URL("data/rules.json", here))), JSON.parse(fs.readFileSync(new URL("data/ports.json", here))));

test("registers five read-only actions", () => {
  const defs = [];
  registerActions({ register: (d) => defs.push(d) });
  assert.deepEqual(defs.map((d) => d.name).sort(), ["get_port_results", "get_rule", "list_rules", "match_build_log", "scan_repo"]);
  assert.ok(defs.every((d) => d.effect === "read"));
});

test("manifest lists the same actions", () => {
  const m = JSON.parse(fs.readFileSync(new URL("agent-manifest.json", here)));
  assert.deepEqual([...m.actions.agentTools].sort(), ["get_port_results", "get_rule", "list_rules", "match_build_log", "scan_repo"]);
});

test("build log matching finds epoll and socket, says nothing for clean output", async () => {
  const hit = await DeskCore.matchBuildLog({ log: "fatal error: sys/epoll.h: No such file or directory\nundefined reference to `socket'" });
  assert.deepEqual(hit.matched.map((x) => x.id).sort(), ["qnx-missing-lsocket", "qnx-no-epoll"]);
  const none = await DeskCore.matchBuildLog({ log: "all good\nbuild finished" });
  assert.equal(none.rules_matched, 0);
});

test("source scan finds signals and respects build-file split", async () => {
  const r = await DeskCore.scanText([
    { path: "src/a.c", text: "#include <sys/epoll.h>\nint f(){return open(\"/proc/self/maps\",0);}" },
    { path: "CMakeLists.txt", text: "target_link_libraries(x pthread dl)\nset(F -ldl)" },
  ]);
  const ids = r.findings.map((f) => f.id);
  assert.ok(ids.includes("qnx-no-epoll") && ids.includes("qnx-proc-self-maps") && ids.includes("qnx-dl-pthread-in-libc"));
});

test("get_rule rejects an unknown id; repo parser rejects junk", async () => {
  await assert.rejects(DeskCore.getRule({ id: "nope" }), /No rule named/);
  assert.throws(() => DeskCore.parseRepo("not a repo!"), /public GitHub repository/);
  assert.deepEqual(DeskCore.parseRepo("https://github.com/libuv/libuv/tree/v1.x"), { owner: "libuv", name: "libuv", ref: "v1.x" });
});

test("port results carry the measured claim and no timing", async () => {
  const p = await DeskCore.getPortResults();
  assert.equal(p.libraries.length, 10);
  assert.ok(!JSON.stringify(p).match(/\bms\b|seconds|latency|faster/i));
});
