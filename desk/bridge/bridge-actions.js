// The reads Portwright Desk shares with other agent sites. All five are read-only and return only
// public rule data, public results, or a scan of a public GitHub repository, so any site may call them.
import { SiteActions } from "../site-actions.js";

/** Shares the read actions with every calling site. */
class BridgeActions {
  static EVERY_SITE = ["*"];

  static registerActions(actions) {
    const facade = {
      register(definition) {
        actions.register({ ...definition, availability: "bridge", callerOrigins: BridgeActions.EVERY_SITE });
      },
    };
    SiteActions.registerActions(facade);
  }
}

export const registerActions = BridgeActions.registerActions;
