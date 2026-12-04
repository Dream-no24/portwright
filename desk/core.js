// Portwright Desk core: deterministic scanning and matching. No model is involved here.
// Used by the page's no-key scanner, by the registered site actions and by the tests.

/** Rules, scanning and log matching for Linux-to-QNX (POSIX RTOS) porting checks. */
export class DeskCore {
  static GITHUB_API = "https://api.github.com";
  static GITHUB_RAW = "https://raw.githubusercontent.com";
  static MAX_FILES = 120;
  static MAX_BYTES = 150000;
  static CODE = /\.(c|cc|cpp|cxx|h|hh|hpp|hxx|inl|ipp)$/i;
  static BUILD = /(^|\/)(CMakeLists\.txt|Makefile(\.am|\.in)?|meson\.build|configure\.ac|[^/]+\.cmake|[^/]+\.mk|BUILD\.bazel)$/i;
  static LOW_PRIORITY = /(^|\/)(tests?|testing|docs?|examples?|samples?|third[_-]?party|vendor|deps|external|benchmarks?|fuzz\w*)\//i;

  static rules = null;
  static ports = null;

  /** Load rules.json and ports.json once, from beside this module. */
  static async load() {
    if (!DeskCore.rules) {
      const get = async (name) => {
        const response = await fetch(new URL(`./data/${name}`, import.meta.url), { cache: "no-store" });
        if (!response.ok) {
          throw new Error(`${name} is unavailable: HTTP ${response.status}.`);
        }
        return response.json();
      };
      DeskCore.rules = await get("rules.json");
      DeskCore.ports = await get("ports.json");
    }
    return { rules: DeskCore.rules, ports: DeskCore.ports };
  }

  /** Use data already in memory (tests under Node cannot fetch file URLs). */
  static useData(rules, ports) {
    DeskCore.rules = rules;
    DeskCore.ports = ports;
  }

  /** Reduce a rule to the fields an agent needs. */
  static brief(rule, full) {
    const out = {
      id: rule.id,
      category: rule.category,
      confirmed_on_qnx_8_0: rule.verified,
      origin: rule.origin,
    };
    if (full) {
      out.explanation = rule.explanation;
      out.fix = rule.fix;
      out.doc_url = rule.doc_url || null;
    }
    return out;
  }

  /** List rules, optionally by category or by words in id, category and explanation. */
  static async listRules(args) {
    const { rules } = await DeskCore.load();
    const words = String(args.query || "").toLowerCase().split(/\W+/).filter((w) => w.length > 1);
    const found = rules.filter((r) => {
      if (args.category && r.category !== args.category) {
        return false;
      }
      const hay = `${r.id} ${r.category} ${r.explanation}`.toLowerCase();
      return words.every((w) => hay.includes(w));
    });
    return {
      total_rules: rules.length,
      confirmed_rules: rules.filter((r) => r.verified).length,
      categories: [...new Set(rules.map((r) => r.category))],
      rules: found.slice(0, 30).map((r) => DeskCore.brief(r, false)),
    };
  }

  /** Return one rule with its explanation and fix. */
  static async getRule(args) {
    const { rules } = await DeskCore.load();
    const rule = rules.find((r) => r.id === args.id);
    if (!rule) {
      throw new Error(`No rule named ${args.id}. Call website_list_rules to see the names.`);
    }
    return DeskCore.brief(rule, true);
  }

  /** Return the ten ported libraries with their measured results. */
  static async getPortResults() {
    return (await DeskCore.load()).ports;
  }

  /** Match pasted compiler or linker output against the error patterns of the rules. */
  static async matchBuildLog(args) {
    const { rules } = await DeskCore.load();
    const log = String(args.log).slice(0, 200000);
    const lines = log.split("\n");
    const matched = [];
    for (const rule of rules) {
      if (!rule.error_regex) {
        continue;
      }
      let re;
      try {
        re = new RegExp(rule.error_regex, "i");
      } catch (error) {
        continue;
      }
      const hits = [];
      for (let i = 0; i < lines.length && hits.length < 3; i += 1) {
        if (re.test(lines[i])) {
          hits.push({ line: i + 1, text: lines[i].trim().slice(0, 200) });
        }
      }
      if (hits.length) {
        matched.push({ ...DeskCore.brief(rule, true), example_lines: hits });
      }
    }
    return {
      lines_read: lines.length,
      rules_matched: matched.length,
      matched,
      note: matched.length ? "Each match is a known Linux-to-QNX difference." : "No rule matches this output. Say so; do not guess a cause.",
    };
  }

  /** Scan source text for Linux-only signals. Returns hits by rule id. */
  static async scanText(files) {
    const { rules } = await DeskCore.load();
    const compiled = [];
    for (const rule of rules) {
      if (rule.source_regex) {
        compiled.push([rule, new RegExp(rule.source_regex)]);
      }
    }
    const byRule = new Map();
    let qnxHints = 0;
    for (const file of files) {
      if (/__QNX__|__QNXNTO__|_QNX_SOURCE/.test(file.text)) {
        qnxHints += 1;
      }
      const buildFile = DeskCore.BUILD.test(file.path);
      const lines = file.text.split("\n");
      for (let i = 0; i < lines.length; i += 1) {
        const line = lines[i];
        if (line.length > 400) {
          continue;
        }
        for (const [rule, re] of compiled) {
          if (rule.id === "qnx-dl-pthread-in-libc" && !buildFile) {
            continue;
          }
          if (rule.id !== "qnx-dl-pthread-in-libc" && buildFile) {
            continue;
          }
          if (re.test(line)) {
            const entry = byRule.get(rule.id) || { rule, count: 0, files: new Set(), hits: [] };
            entry.count += 1;
            entry.files.add(file.path);
            if (entry.hits.length < 4) {
              entry.hits.push({ file: file.path, line: i + 1, text: line.trim().slice(0, 140) });
            }
            byRule.set(rule.id, entry);
          }
        }
      }
    }
    const findings = [...byRule.values()]
      .sort((a, b) => Number(b.rule.verified) - Number(a.rule.verified) || b.count - a.count)
      .map((e) => ({
        ...DeskCore.brief(e.rule, true),
        occurrences: e.count,
        files_with_hits: e.files.size,
        examples: e.hits,
      }));
    return { findings, files_with_qnx_checks: qnxHints };
  }

  /** Split "owner/name", a github.com URL, or either with /tree/<ref>. */
  static parseRepo(input) {
    const text = String(input).trim().replace(/\.git$/, "");
    const m = text.match(/^(?:https?:\/\/github\.com\/)?([\w.-]+)\/([\w.-]+)(?:\/tree\/([^\s]+))?\/?$/);
    if (!m) {
      throw new Error("Give a public GitHub repository as owner/name or a github.com URL.");
    }
    return { owner: m[1], name: m[2], ref: m[3] || "" };
  }

  /** Fetch JSON from GitHub and explain the common failures. */
  static async githubJson(url) {
    const response = await fetch(url, { headers: { Accept: "application/vnd.github+json" }, credentials: "omit" });
    if (response.status === 404) {
      throw new Error("Repository or branch not found. Only public repositories can be scanned.");
    }
    if (response.status === 403 || response.status === 429) {
      throw new Error("GitHub's anonymous rate limit was reached for this browser. Wait a few minutes and try again.");
    }
    if (!response.ok) {
      throw new Error(`GitHub answered ${response.status}.`);
    }
    return response.json();
  }

  /** Pick the files to read: build files and source files, library code before tests. */
  static pickFiles(tree) {
    const candidates = tree.filter((n) => n.type === "blob" && n.size <= DeskCore.MAX_BYTES
      && (DeskCore.CODE.test(n.path) || DeskCore.BUILD.test(n.path)));
    const rank = (n) => (DeskCore.LOW_PRIORITY.test(n.path) ? 2 : DeskCore.BUILD.test(n.path) ? 0 : 1);
    candidates.sort((a, b) => rank(a) - rank(b) || a.path.localeCompare(b.path));
    return candidates;
  }

  /** Scan a public GitHub repository in the visitor's browser. */
  static async scanRepo(args, progress) {
    const { owner, name, ref } = DeskCore.parseRepo(args.repo);
    const meta = await DeskCore.githubJson(`${DeskCore.GITHUB_API}/repos/${owner}/${name}`);
    const branch = ref || meta.default_branch;
    const tree = await DeskCore.githubJson(`${DeskCore.GITHUB_API}/repos/${owner}/${name}/git/trees/${encodeURIComponent(branch)}?recursive=1`);
    const all = DeskCore.pickFiles(tree.tree || []);
    const chosen = all.slice(0, DeskCore.MAX_FILES);
    const files = [];
    let next = 0;
    const worker = async () => {
      while (next < chosen.length) {
        const node = chosen[next];
        next += 1;
        try {
          const response = await fetch(`${DeskCore.GITHUB_RAW}/${owner}/${name}/${tree.sha}/${node.path.split("/").map(encodeURIComponent).join("/")}`, { credentials: "omit" });
          if (response.ok) {
            files.push({ path: node.path, text: await response.text() });
          }
        } catch (error) {
          // A file that cannot be read is skipped and counted below.
        }
        if (progress) {
          progress(files.length, chosen.length);
        }
      }
    };
    await Promise.all(Array.from({ length: 6 }, worker));
    const scanned = await DeskCore.scanText(files);
    return {
      repository: `${owner}/${name}`,
      branch,
      commit: tree.sha,
      language: meta.language,
      files_read: files.length,
      files_matching_source_or_build: all.length,
      files_skipped_for_size_or_cap: all.length - files.length,
      tree_truncated_by_github: Boolean(tree.truncated),
      ...scanned,
      method: "Static text scan for Linux-only calls, headers and link flags. It does not build anything and does not read comments or #if guards, so a hit can already be handled. files_with_qnx_checks counts files that already mention __QNX__ or _QNX_SOURCE.",
    };
  }
}
