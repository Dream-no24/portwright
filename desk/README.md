# Portwright Desk

An open agentic website for the Open Agentic Web Challenge. Scan a public C/C++ repository, or paste a failed build log, and see which Linux-only code breaks a port to QNX 8.0 and how to fix it. The rules come from the [portwright](../README.md) tool and ten real ports (see `data/ports.json`).

Live: https://portwright-desk.pages.dev/

- `agent-manifest.json`, `portwright_desk.network.json` (built from `portwright_desk.hocon`): the agent network, four agents, no code.
- `core.js`: deterministic scan and match code. No model is involved. `site-actions.js` registers it as five read-only actions; `bridge/bridge-actions.js` shares them with other agentic sites.
- `runtime/`: the browser runtime from [cognizant-ai-labs/agentic-web](https://github.com/cognizant-ai-labs/agentic-web) (`skills/agentify-website/runtime`), unchanged.
- Inference is the visitor's: bring your own key, or connect OpenRouter or Otari. The site pays for no model calls.

Build and test: `node <agentic-web>/skills/agentify-website/scripts/build_network.mjs portwright_desk.hocon --manifest agent-manifest.json --check`, then `node --test "tests/*.test.mjs"`.

The scan is a static text scan. It does not build anything and cannot see `#if` guards. Results describe the ported libraries only, not QNX itself.
