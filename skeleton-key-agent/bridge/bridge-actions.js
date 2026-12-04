// What Skeleton Key shares with other agent sites: the read actions only. Benefits and counseling sites can
// ask for a cited decision, the routes and the fictional samples. No file is ever created for a caller.
import { SiteActions } from "../site-actions.js";

/** Shares the read-only actions with every calling site. */
class BridgeActions {
  static EVERY_SITE = ["*"];

  static registerActions(actions) {
    for (const def of SiteActions.reads()) {
      actions.register({ ...def, availability: "bridge", callerOrigins: BridgeActions.EVERY_SITE });
    }
  }
}

export const registerActions = BridgeActions.registerActions;
