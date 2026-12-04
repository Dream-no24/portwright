import { SkCore } from "./core.js";

/** Registers the Skeleton Key actions. Reads change nothing; the two file actions are irreversible and ask first. */
class SiteActions {
  static registerActions(actions) {
    for (const def of SiteActions.reads()) {
      actions.register(def);
    }
    for (const def of SiteActions.writes()) {
      actions.register(def);
    }
  }

  static reads() {
    const facts = SkCore.factsSchema();
    return [
      {
        name: "list_samples",
        description: "List the fictional sample notices and sample proof documents (pay stubs, a volunteer letter, a school letter) that anyone can use to try the flow. Real documents are never uploaded here.",
        effect: "read",
        inputSchema: { type: "object", additionalProperties: false, properties: {} },
        execute: () => SkCore.listSamples(),
      },
      {
        name: "get_sample",
        description: "Read one fictional sample: a notice (id notice-la or notice-ne) or a proof document (paystub-1, paystub-2, school-enrollment, volunteer-letter). Returns the recorded reading: for a notice, what is asked, the deadline, case ID and how to respond; for a proof, the extracted hours and income.",
        effect: "read",
        inputSchema: { type: "object", additionalProperties: false, required: ["id"], properties: { id: { type: "string", minLength: 3, maxLength: 40 } } },
        execute: (args) => SkCore.getSample(args),
      },
      {
        name: "combine_facts",
        description: "Add up hours and income from several proof readings (for example two pay stubs) exactly. Use it instead of adding in your head. Pass the facts objects as parts.",
        effect: "read",
        inputSchema: { type: "object", additionalProperties: false, required: ["parts"], properties: { parts: { type: "array", minItems: 1, maxItems: 12, items: facts } } },
        execute: (args) => SkCore.combineFacts(args),
      },
      {
        name: "check_medicaid_status",
        description: "Decide a person's Medicaid community-engagement status for one month from facts: MEETS, EXEMPT or NEEDS_MORE, with every reason citing its exact legal clause. The rules engine decides, not a model. Leave out any fact that is not known; never guess one.",
        effect: "read",
        inputSchema: { type: "object", additionalProperties: false, required: ["facts"], properties: { facts } },
        execute: (args) => SkCore.checkMedicaid(args),
      },
      {
        name: "check_snap_status",
        description: "Decide a person's status under SNAP's time limit for able-bodied adults from facts, with cited clauses. Optionally pass the past months (month as YYYY-MM and entry countable, working, exempt or none) to count how many of the 3 countable months in the 36-month window are left.",
        effect: "read",
        inputSchema: {
          type: "object", additionalProperties: false, required: ["facts"],
          properties: {
            facts,
            endMonth: { type: "string", minLength: 2 },
            months: { type: "array", maxItems: 36, items: { type: "object", additionalProperties: false, required: ["month", "entry"], properties: { month: { type: "string", minLength: 2 }, entry: { type: "string", enum: ["countable", "working", "exempt", "none"] } } } },
          },
        },
        execute: (args) => SkCore.checkSnap(args),
      },
      {
        name: "get_submission_routes",
        description: "List the ways to send the paperwork (online, email, fax, mail, phone, in person) for a state's Medicaid verification, or the generic SNAP routes. Only verified details are returned; if a state has none, say so.",
        effect: "read",
        inputSchema: { type: "object", additionalProperties: false, required: ["program"], properties: { program: { type: "string", enum: ["medicaid", "snap"] }, state: { type: "string", minLength: 2, description: "Two-letter state code, for medicaid." } } },
        execute: (args) => SkCore.routes(args),
      },
    ];
  }

  static writes() {
    const facts = SkCore.factsSchema();
    return [
      {
        name: "download_reminders",
        description: "Create a calendar file (.ics) with reminders and save it to this device's downloads. Nothing is sent anywhere. The visitor confirms first. For medicaid give the notice deadline and the renewal date (YYYY-MM-DD); for snap give the month end and optionally the notice deadline.",
        effect: "irreversible",
        inputSchema: {
          type: "object", additionalProperties: false, required: ["program"],
          properties: {
            program: { type: "string", enum: ["medicaid", "snap"] },
            deadline: { type: "string", minLength: 2 },
            renewalDate: { type: "string", minLength: 2 },
            monthEnd: { type: "string", minLength: 2 },
          },
        },
        execute: (args) => SkCore.reminders(args),
      },
      {
        name: "download_filled_form",
        description: "Fill the state's official verification form (Louisiana PDF or Nebraska declaration) from the facts and save it to this device's downloads. Nothing is sent anywhere; the person must review and send it themselves. The visitor confirms first.",
        effect: "irreversible",
        inputSchema: { type: "object", additionalProperties: false, required: ["state", "facts"], properties: { state: { type: "string", enum: ["LA", "NE"] }, facts } },
        execute: (args) => SkCore.filledForm(args),
      },
    ];
  }
}

export { SiteActions };
export const registerActions = SiteActions.registerActions;
