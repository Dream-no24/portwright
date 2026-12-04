# Skeleton Key, the open agentic website

Live: https://skeleton-key-agent.pages.dev/

An open agentic website for the Open Agentic Web Challenge. It turns a Medicaid or SNAP work-requirement notice into a cited decision, the right form and calendar reminders. The law is code with tests; the model only reads and explains.

- Engine: [Dream-no24/skeleton-key](https://github.com/Dream-no24/skeleton-key) (MIT, first submitted to Kiroween 2026). `engine.js` here is that engine bundled unchanged with esbuild from `engine-entry.ts`.
- New in this version (built during the challenge): the agent network `skeleton_key.hocon` (4 agents, no code), the browser runtime wiring, eight actions (`site-actions.js`; six read-only, two file-creating actions that ask the visitor first), a no-key sample walkthrough, and the bridge so other agentic sites can call the read-only actions.
- `runtime/` is the unchanged runtime from [cognizant-ai-labs/agentic-web](https://github.com/cognizant-ai-labs/agentic-web).
- Public demo uses fictional SAMPLE documents only. It never submits anything, and never stores documents. Not an official decision, not legal advice.

Build and test: `node <agentic-web>/skills/agentify-website/scripts/build_network.mjs skeleton_key.hocon --manifest agent-manifest.json --check`, then `node --test "tests/*.test.mjs"`.
