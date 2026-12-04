/** Boots the browser runtime in the assistant section. Portwright Desk has only read actions, so no confirmation dialogs. */
export class AssistantMount {
  static GREETING = "I can scan a public GitHub repository for Linux-only code that breaks a QNX 8.0 port, explain a build error, or show the results of ten real ports. Try one of the sample questions.";

  static async start() {
    const status = document.querySelector("#assistant-status");
    const siteBase = new URL("./", import.meta.url).href;
    try {
      const { boot } = await import("./runtime/index.js");
      const booted = await boot("#agent-app", {
        originUrl: siteBase,
        sandboxWorkerUrl: new URL("runtime/sandbox-worker.js", siteBase).href,
      });
      AssistantMount.engine = booted.engine;
      const needsKey = !booted.engine.mockLLM && (!booted.engine.byokKey || booted.engine.byokKey === "demo");
      status.textContent = needsKey
        ? "The assistant needs an AI provider key (or an OpenRouter or Otari connection). Add it in AI model settings below. The scanner above works without one."
        : "Assistant connected to this page.";
      if (!needsKey) {
        const first = document.querySelector("#ns-msgs .ns-msg.bot");
        if (first) {
          first.textContent = AssistantMount.GREETING;
        }
      }
      return booted.engine;
    } catch (error) {
      status.textContent = "The assistant could not load. The scanner above still works.";
      console.error("Assistant startup failed", error);
      return null;
    }
  }
}

if (typeof window !== "undefined") {
  await AssistantMount.start();
}
