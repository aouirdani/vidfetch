import { withSourceOverlay } from "../../deploy/home/source-overlay.mjs";

// OVH and the Pi build the shared server with pinned production behavior.
export function withWorkerTransferLogging(build) {
  return withSourceOverlay("vidfetch-home-worker", new URL("./transfer-logging.patch", import.meta.url),
    ["backend/server.ts", "backend/tests/backend.test.ts"], build);
}
