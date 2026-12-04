import { DeskCore } from "./core.js";

/** Registers the Portwright Desk read actions. All are reads; nothing here changes a page or a repository. */
class SiteActions {
  static registerActions(actions) {
    actions.register(SiteActions.scanRepoAction());
    actions.register(SiteActions.matchLogAction());
    actions.register(SiteActions.listRulesAction());
    actions.register(SiteActions.getRuleAction());
    actions.register(SiteActions.resultsAction());
  }

  static scanRepoAction() {
    return {
      name: "scan_repo",
      description: "Scan a public GitHub repository, in the visitor's browser, for Linux-only code that breaks when porting to QNX 8.0 or another POSIX RTOS: epoll, eventfd, prctl, /proc files, link.h, MAP_ANONYMOUS and more. Returns findings by rule with file and line examples, how many files were read, and how many files already mention __QNX__. Static text scan only; it does not build. Takes a few seconds.",
      effect: "read",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["repo"],
        properties: { repo: { type: "string", minLength: 3, maxLength: 200, description: "owner/name or a github.com URL, optionally with /tree/<branch>." } },
      },
      execute: DeskCore.scanRepo.bind(DeskCore),
    };
  }

  static matchLogAction() {
    return {
      name: "match_build_log",
      description: "Match pasted compiler or linker output against the error patterns of the known Linux-to-QNX rules. Returns each matching rule with its explanation, fix and the log lines that matched. If nothing matches it says so.",
      effect: "read",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["log"],
        properties: { log: { type: "string", minLength: 3, maxLength: 200000, description: "Build output copied from a failed QNX build." } },
      },
      execute: DeskCore.matchBuildLog.bind(DeskCore),
    };
  }

  static listRulesAction() {
    return {
      name: "list_rules",
      description: "List the porting rules, optionally filtered by category or words. Says how many rules there are and how many are confirmed on a real QNX 8.0 system.",
      effect: "read",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        properties: {
          category: { type: "string", maxLength: 60, description: "Exact category such as headers-io or procfs." },
          query: { type: "string", maxLength: 100, description: "Words to look for." },
        },
      },
      execute: DeskCore.listRules.bind(DeskCore),
    };
  }

  static getRuleAction() {
    return {
      name: "get_rule",
      description: "Read one rule by id: what differs on QNX, the fix recipe, the QNX documentation link and whether it is confirmed on QNX 8.0.",
      effect: "read",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["id"],
        properties: { id: { type: "string", minLength: 3, maxLength: 80, description: "A rule id such as qnx-no-epoll." } },
      },
      execute: DeskCore.getRule.bind(DeskCore),
    };
  }

  static resultsAction() {
    return {
      name: "get_port_results",
      description: "Read the measured results of the ten real libraries ported to QNX 8.0 with this rule set: how each was fixed, the patch size, and how many of the library's own tests pass on QNX. Includes the upstream pull requests.",
      effect: "read",
      inputSchema: { type: "object", additionalProperties: false, properties: {} },
      execute: DeskCore.getPortResults.bind(DeskCore),
    };
  }
}

export { SiteActions };
export const registerActions = SiteActions.registerActions;
