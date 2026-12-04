// Skeleton Key site core. The decisions come from the Skeleton Key engine (engine.js, built unchanged from
// github.com/Dream-no24/skeleton-key). Nothing here asks a model to decide anything.
const FACT_FIELDS = {
  number: ["workHoursThisMonth", "communityServiceHoursThisMonth", "workProgramHoursThisMonth", "combinedQualifyingHoursThisMonth", "monthlyIncome", "sixMonthAverageMonthlyIncome", "dependentChildAge", "ageYears", "consecutiveVerificationMonthsRequired", "renewalMonthsProvided"],
  boolean: ["educationEnrolledHalfTime", "isSeasonalWorker", "isFormerFosterYouth", "isAmericanIndianOrAlaskaNative", "isCaretakerOfChildUnder14", "isCaretakerOfDisabledIndividual", "isVeteranWithTotalDisabilityRating", "isMedicallyFragile", "isCompliantWithTANFWorkRequirements", "isMemberOfSNAPHousehold", "isExemptFromSNAPWorkRequirement", "isInDrugAlcoholTreatment", "isInmateOfPublicInstitution", "isPregnant", "isInPostpartumPeriod", "entitledToMedicarePartA", "enrolledInMedicarePartB", "isMandatoryCategoricallyNeedy", "wasInmateInPriorThreeMonths", "isInInpatientOrNursingCare", "hardshipExemptionRequested", "countyHasDisasterDeclarationOrHighUnemployment", "isOnExtendedMedicalTravel", "stateHasDictatedSpecificMonths", "isUnfitForWork", "isIndianUrbanIndianOrCaliforniaIndian", "isInWorkfare"],
};
const SUMMED = ["workHoursThisMonth", "communityServiceHoursThisMonth", "workProgramHoursThisMonth", "combinedQualifyingHoursThisMonth", "monthlyIncome"];

/** Loads the engine bundle and the sample data once. */
export class SkCore {
  static engine = null;
  static samples = null;

  static async load() {
    if (!SkCore.engine) {
      SkCore.engine = await import("./engine.js");
      const r = await fetch(new URL("./data/samples.json", import.meta.url), { cache: "no-store" });
      if (!r.ok) {
        throw new Error(`samples.json is unavailable: HTTP ${r.status}.`);
      }
      SkCore.samples = await r.json();
    }
    return SkCore;
  }

  static useData(engine, samples) {
    SkCore.engine = engine;
    SkCore.samples = samples;
  }

  /** JSON Schema for the facts object the rules read. Every field is optional; leave out what is unknown. */
  static factsSchema() {
    const properties = {};
    for (const f of FACT_FIELDS.number) {
      properties[f] = { type: "number", minimum: 0, maximum: 100000 };
    }
    for (const f of FACT_FIELDS.boolean) {
      properties[f] = { type: "boolean" };
    }
    properties.verificationType = { type: "string", enum: ["application", "renewal"] };
    properties.memberName = { type: "string", maxLength: 80 };
    properties.caseId = { type: "string", maxLength: 40 };
    return { type: "object", additionalProperties: false, properties };
  }

  static cleanFacts(facts) {
    const out = {};
    for (const [k, v] of Object.entries(facts || {})) {
      if (v !== null && v !== undefined) {
        out[k] = v;
      }
    }
    return out;
  }

  static async listSamples() {
    await SkCore.load();
    const s = SkCore.samples;
    return {
      note: s._note,
      notices: Object.entries(s.notices).map(([id, n]) => ({ id: `notice-${id}`, state: n.state })),
      documents: Object.keys(s.documents).map((id) => ({ id })),
    };
  }

  static async getSample(args) {
    await SkCore.load();
    const s = SkCore.samples;
    if (args.id.startsWith("notice-")) {
      const n = s.notices[args.id.slice(7)];
      if (!n) {
        throw new Error("No such sample notice. Call website_list_samples.");
      }
      const { image, ...rest } = n;
      return { sample: true, fictional: true, kind: "notice reading", ...rest };
    }
    const d = s.documents[args.id];
    if (!d) {
      throw new Error("No such sample document. Call website_list_samples.");
    }
    return { sample: true, fictional: true, kind: "proof document reading", id: args.id, facts: d.facts };
  }

  /** Add up hours and income from several readings. The sum is exact; a model must not do it. */
  static combineFacts(args) {
    const total = {};
    const names = new Set();
    for (const part of args.parts) {
      for (const [k, v] of Object.entries(SkCore.cleanFacts(part))) {
        if (SUMMED.includes(k) && typeof v === "number") {
          total[k] = Math.round(((total[k] || 0) + v) * 100) / 100;
        } else if (k === "memberName") {
          names.add(v);
        } else {
          total[k] = v;
        }
      }
    }
    if (names.size === 1) {
      total.memberName = [...names][0];
    }
    return { combined: total, parts: args.parts.length, note: names.size > 1 ? "The readings name different people; no name was kept." : undefined };
  }

  static async checkMedicaid(args) {
    await SkCore.load();
    const facts = SkCore.cleanFacts(args.facts);
    const d = SkCore.engine.evaluateMedicaid(facts);
    return { rule_pack: "Medicaid community engagement (SSA 1902(xx))", decided_by: "rules engine, not a model", ...SkCore.shape(d) };
  }

  static async checkSnap(args) {
    await SkCore.load();
    const facts = SkCore.cleanFacts(args.facts);
    const d = SkCore.engine.evaluateSnap(facts);
    const out = { rule_pack: "SNAP able-bodied adults time limit (FNA 6(o))", decided_by: "rules engine, not a model", ...SkCore.shape(d) };
    if (args.months) {
      const entries = {};
      for (const m of args.months) {
        entries[m.month] = m.entry;
      }
      out.time_limit = SkCore.engine.summarizeSnapMonths(entries, args.endMonth || args.months[args.months.length - 1].month);
      delete out.time_limit.window;
    }
    return out;
  }

  static shape(d) {
    return { status: d.status, reasons: d.reasons.map((r) => ({ status: r.status, reason: r.reason, source: r.source })) };
  }

  static async routes(args) {
    await SkCore.load();
    if (args.program === "snap") {
      return { program: "snap", routes: SkCore.engine.getSnapRoutes(), note: "Generic SNAP routes; no state contact details are invented." };
    }
    const routes = SkCore.engine.getRoutes(args.state);
    return { program: "medicaid", state: args.state, routes, note: routes.length ? undefined : "No verified routes for this state. Say so, and tell the person to use the number or address printed on their notice." };
  }

  static download(name, mime, data) {
    const url = URL.createObjectURL(new Blob([data], { type: mime }));
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  static async reminders(args) {
    await SkCore.load();
    const E = SkCore.engine;
    let list;
    let prod;
    if (args.program === "snap") {
      list = E.generateSnapReminders(args.deadline ? new Date(args.deadline) : null, new Date(args.monthEnd));
      prod = E.SNAP_PRODID;
    } else {
      list = E.generateReminders(new Date(args.deadline), new Date(args.renewalDate));
    }
    const ics = E.toICSFile(list, prod);
    SkCore.download("reminders.ics", "text/calendar", ics);
    return { created: "reminders.ics", events: list.map((r) => r.summary), saved_to: "this device's downloads only" };
  }

  static async filledForm(args) {
    await SkCore.load();
    let template;
    if (args.state === "LA") {
      const r = await fetch(new URL("./forms/la-verification-form.pdf", import.meta.url));
      if (!r.ok) {
        throw new Error("The Louisiana form template could not be loaded.");
      }
      template = new Uint8Array(await r.arrayBuffer());
    }
    const bytes = await SkCore.engine.fillForm(SkCore.cleanFacts(args.facts), args.state, template, new Date());
    SkCore.download(`verification-form-${args.state}.pdf`, "application/pdf", bytes);
    return { created: `verification-form-${args.state}.pdf`, saved_to: "this device's downloads only", sent_anywhere: false, note: "The person must review it and send it themselves." };
  }
}
