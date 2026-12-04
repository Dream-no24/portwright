import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import * as engine from "../engine.js";
import { SkCore } from "../core.js";
import { registerActions } from "../site-actions.js";

const here = new URL("../", import.meta.url);
SkCore.useData(engine, JSON.parse(fs.readFileSync(new URL("data/samples.json", here))));

test("actions: six reads and two irreversible file actions, all listed in the manifest", () => {
  const defs = [];
  registerActions({ register: (d) => defs.push(d) });
  const m = JSON.parse(fs.readFileSync(new URL("agent-manifest.json", here)));
  assert.deepEqual(defs.map((d) => d.name).sort(), [...m.actions.agentTools].sort());
  assert.deepEqual(defs.filter((d) => d.effect === "irreversible").map((d) => d.name).sort(), ["download_filled_form", "download_reminders"]);
});

test("two sample pay stubs combine to 82 hours and 943 dollars, and the engine says MEETS with citations", async () => {
  const a = await SkCore.getSample({ id: "paystub-1" });
  const b = await SkCore.getSample({ id: "paystub-2" });
  const { combined } = SkCore.combineFacts({ parts: [a.facts, b.facts] });
  assert.equal(combined.workHoursThisMonth, 82);
  assert.equal(combined.monthlyIncome, 943);
  const d = await SkCore.checkMedicaid({ facts: combined });
  assert.equal(d.status, "MEETS");
  assert.ok(d.reasons.length > 0 && d.reasons.every((r) => /§|SSA|CMS|CIB|U\.S\.C|Pub/i.test(r.source)));
});

test("one stub alone is NEEDS_MORE (44 hours); an excluded person is EXEMPT", async () => {
  const one = await SkCore.checkMedicaid({ facts: (await SkCore.getSample({ id: "paystub-1" })).facts });
  assert.equal(one.status, "NEEDS_MORE");
  const ex = await SkCore.checkMedicaid({ facts: { isPregnant: true } });
  assert.equal(ex.status, "EXEMPT");
});

test("routes: Louisiana has verified routes; an unknown state says so; unknown sample is refused", async () => {
  assert.ok((await SkCore.routes({ program: "medicaid", state: "LA" })).routes.length > 0);
  assert.match((await SkCore.routes({ program: "medicaid", state: "ZZ" })).note, /No verified routes/);
  await assert.rejects(SkCore.getSample({ id: "nope-1" }), /No such sample/);
});

test("snap: month tracker counts countable months", async () => {
  const r = await SkCore.checkSnap({ facts: { workHoursThisMonth: 10 }, endMonth: "2026-11", months: [{ month: "2026-09", entry: "countable" }, { month: "2026-10", entry: "countable" }] });
  assert.equal(r.time_limit.countable, 2);
  assert.equal(r.time_limit.remaining, 1);
});

test("facts schema accepts known fields only", () => {
  const s = SkCore.factsSchema();
  assert.equal(s.additionalProperties, false);
  assert.ok(s.properties.workHoursThisMonth && s.properties.isPregnant);
});
