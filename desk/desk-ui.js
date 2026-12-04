import { DeskCore } from "./core.js";

/** The no-key panels: repository scan and build-log match, run by the same code the agents call. */
class DeskUi {
  static esc(s) {
    const d = document.createElement("div");
    d.textContent = String(s);
    return d.innerHTML;
  }

  static card(f) {
    const badge = f.confirmed_on_qnx_8_0 ? '<span class="ok">confirmed on QNX 8.0</span>' : '<span class="un">not yet confirmed</span>';
    const ex = (f.examples || f.example_lines || []).map((e) => `<li><code>${DeskUi.esc(e.file ? `${e.file}:${e.line}` : `line ${e.line}`)}</code> <span>${DeskUi.esc(e.text)}</span></li>`).join("");
    const count = f.occurrences ? `<b>${f.occurrences}</b> place${f.occurrences > 1 ? "s" : ""} in ${f.files_with_hits} file${f.files_with_hits > 1 ? "s" : ""}` : "matched in your log";
    return `<article class="finding"><h4>${DeskUi.esc(f.id)} ${badge}</h4><p class="meta">${DeskUi.esc(f.category)} · ${count}</p><p>${DeskUi.esc(f.explanation)}</p><p class="fix"><b>Fix.</b> ${DeskUi.esc(f.fix)}</p><ul>${ex}</ul>${f.doc_url ? `<p><a href="${DeskUi.esc(f.doc_url)}" rel="noopener">QNX documentation</a></p>` : ""}</article>`;
  }

  static async runScan(form, out) {
    const btn = form.querySelector("button");
    btn.disabled = true;
    out.innerHTML = '<p role="status">Reading the repository from GitHub…</p>';
    try {
      const r = await DeskCore.scanRepo({ repo: form.repo.value }, (n, t) => { out.firstChild.textContent = `Reading files… ${n} of ${t}`; });
      const head = `<p class="summary"><b>${DeskUi.esc(r.repository)}</b> @ ${DeskUi.esc(r.branch)} (${DeskUi.esc(r.commit.slice(0, 7))}): read ${r.files_read} of ${r.files_matching_source_or_build} source and build files${r.files_skipped_for_size_or_cap ? `, skipped ${r.files_skipped_for_size_or_cap}` : ""}. ${r.files_with_qnx_checks} already mention <code>__QNX__</code>. <b>${r.findings.length}</b> rule${r.findings.length === 1 ? "" : "s"} triggered.</p>`;
      out.innerHTML = head + (r.findings.length ? r.findings.map(DeskUi.card).join("") : "<p>No known signal found by this static scan. That is not proof the code builds.</p>") + `<p class="note">${DeskUi.esc(r.method)}</p>`;
    } catch (e) {
      out.innerHTML = `<p class="err" role="alert">${DeskUi.esc(e.message)}</p>`;
    } finally {
      btn.disabled = false;
    }
  }

  static async runLog(form, out) {
    try {
      const r = await DeskCore.matchBuildLog({ log: form.log.value });
      out.innerHTML = `<p class="summary">${r.lines_read} lines read, <b>${r.rules_matched}</b> rule${r.rules_matched === 1 ? "" : "s"} matched.</p>` + (r.matched.length ? r.matched.map(DeskUi.card).join("") : `<p>${DeskUi.esc(r.note)}</p>`);
    } catch (e) {
      out.innerHTML = `<p class="err" role="alert">${DeskUi.esc(e.message)}</p>`;
    }
  }

  static async results(out) {
    const p = await DeskCore.getPortResults();
    const rows = p.libraries.map((l) => `<tr><td>${DeskUi.esc(l.library)}</td><td>${DeskUi.esc(l.how_it_was_fixed)}</td><td>${DeskUi.esc(l.patch_size)}</td><td>${DeskUi.esc(l.own_tests_on_qnx_8_0)}</td><td>${l.upstream_pull_request ? `<a href="${DeskUi.esc(l.upstream_pull_request)}" rel="noopener">PR</a>` : ""}</td></tr>`).join("");
    out.innerHTML = `<p>${DeskUi.esc(p.summary)} ${DeskUi.esc(p.measured)}</p><table><thead><tr><th>Library</th><th>Fixed by</th><th>Patch</th><th>Its own tests on QNX 8.0</th><th></th></tr></thead><tbody>${rows}</tbody></table><p><a href="${DeskUi.esc(p.source)}" rel="noopener">Full table and logs</a></p>`;
  }

  static start() {
    const scan = document.querySelector("#scan-form");
    scan.addEventListener("submit", (e) => { e.preventDefault(); DeskUi.runScan(scan, document.querySelector("#scan-out")); });
    document.querySelectorAll("[data-repo]").forEach((b) => b.addEventListener("click", () => { scan.repo.value = b.dataset.repo; scan.requestSubmit(); }));
    const log = document.querySelector("#log-form");
    log.addEventListener("submit", (e) => { e.preventDefault(); DeskUi.runLog(log, document.querySelector("#log-out")); });
    document.querySelector("#log-sample").addEventListener("click", () => { log.log.value = "src/loop.cpp:12:10: fatal error: sys/epoll.h: No such file or directory\n   12 | #include <sys/epoll.h>\nld: undefined reference to `socket'\nld: cannot find -lregex-missing\nerror: 'MAP_ANONYMOUS' was not declared in this scope"; log.requestSubmit(); });
    DeskUi.results(document.querySelector("#results-out"));
  }
}

DeskUi.start();
