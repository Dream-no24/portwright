import { SkCore } from "./core.js";

/** No-key sample walkthrough: the same code and the same engine the agents call. */
class Walk {
  static esc(s) { const d = document.createElement("div"); d.textContent = String(s); return d.innerHTML; }
  static state = { notice: null, facts: null, decision: null };

  static async step1(id) {
    const n = await SkCore.getSample({ id });
    const img = (await SkCore.load()).samples.notices[id.slice(7)].image;
    Walk.state.notice = n;
    document.querySelector("#s1-out").innerHTML = `<div class="two"><img src="${img}" alt="Fictional sample notice, watermarked SAMPLE"><div><p><b>What it asks.</b> ${Walk.esc(n.request)}</p><p><b>Deadline.</b> ${Walk.esc(n.deadlineDate)} · <b>Case.</b> ${Walk.esc(n.caseId)} · <b>State.</b> ${Walk.esc(n.state)}</p><p><b>How to respond.</b> ${Walk.esc(n.howToRespond)}</p><p class="note">Recorded reading of a fictional sample. Real documents are never uploaded here.</p></div></div>`;
    document.querySelector("#step2").hidden = false;
  }

  static async step2(ids) {
    const parts = [];
    for (const id of ids) { parts.push((await SkCore.getSample({ id })).facts); }
    const { combined } = SkCore.combineFacts({ parts });
    Walk.state.facts = combined;
    const d = await SkCore.checkMedicaid({ facts: combined });
    Walk.state.decision = d;
    const rows = d.reasons.map((r) => `<tr><td>${Walk.esc(r.status)}</td><td>${Walk.esc(r.reason)}</td><td><code>${Walk.esc(r.source)}</code></td></tr>`).join("");
    document.querySelector("#s2-out").innerHTML = `<p class="verdict v-${d.status}">${Walk.esc(d.status.replace("_", " "))}</p><p>Combined from ${ids.length} sample document${ids.length > 1 ? "s" : ""}: ${Walk.esc(Object.entries(combined).filter(([k]) => k !== "memberName").map(([k, v]) => `${k} ${v}`).join(", "))}.</p><table><thead><tr><th>Result</th><th>Why</th><th>Law</th></tr></thead><tbody>${rows}</tbody></table><p class="note">Decided by the rules engine (code with tests), not by a model. Not an official decision.</p>`;
    document.querySelector("#step3").hidden = false;
    const r = await SkCore.routes({ program: "medicaid", state: Walk.state.notice?.state || "LA" });
    document.querySelector("#s3-out").innerHTML = r.routes.length ? `<ul class="routes">${r.routes.map((x) => `<li><b>${Walk.esc(x.label)}</b>${x.detail ? `: ${Walk.esc(x.detail)}` : ""}${x.url ? ` <a href="${Walk.esc(x.url)}" rel="noopener">link</a>` : ""}</li>`).join("")}</ul>` : `<p>${Walk.esc(r.note)}</p>`;
  }

  static async confirmThen(msg, fn, out) {
    if (!window.confirm(msg)) { out.textContent = "Cancelled. Nothing was created."; return; }
    try { const r = await fn(); out.textContent = `Saved ${r.created} to your downloads. Nothing was sent anywhere. Review it, then send it yourself.`; } catch (e) { out.textContent = e.message; }
  }

  static start() {
    document.querySelectorAll("[data-notice]").forEach((b) => b.addEventListener("click", () => Walk.step1(b.dataset.notice)));
    document.querySelector("#use-stubs").addEventListener("click", () => Walk.step2(["paystub-1", "paystub-2"]));
    document.querySelector("#use-volunteer").addEventListener("click", () => Walk.step2(["volunteer-letter", "school-enrollment"]));
    const out = document.querySelector("#s4-out");
    document.querySelector("#get-form").addEventListener("click", () => Walk.confirmThen("Fill the official form from these sample facts and save it to your downloads? Nothing is sent anywhere.", () => SkCore.filledForm({ state: Walk.state.notice?.state === "NE" ? "NE" : "LA", facts: Walk.state.facts }), out));
    document.querySelector("#get-ics").addEventListener("click", () => Walk.confirmThen("Create a calendar file with the deadline and renewal reminders in your downloads? Nothing is sent anywhere.", () => { const dl = Walk.state.notice?.deadlineDate || "2026-12-24"; const d = new Date(dl); const renew = new Date(d); renew.setMonth(renew.getMonth() + 6); return SkCore.reminders({ program: "medicaid", deadline: dl, renewalDate: renew.toISOString().slice(0, 10) }); }, out));
  }
}
Walk.start();
