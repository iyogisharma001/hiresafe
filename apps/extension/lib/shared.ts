// The only file that reaches into the website's code, so both apps keep one API contract
// (types generated from services/api/openapi.json) and the same polling pace.
import type { components } from "../../web/src/lib/api/schema";

export { POLL_GIVE_UP_MS, isFinished, nextDelay } from "../../web/src/lib/poll";

export type CheckResponse = components["schemas"]["CheckResponse"];
export type CreateCheckResponse = components["schemas"]["CreateCheckResponse"];
export type Report = components["schemas"]["Report"];
