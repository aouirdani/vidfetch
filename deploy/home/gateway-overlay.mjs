import { withSourceOverlay } from "./source-overlay.mjs";

const files = ["main.ts", "server.ts", "tests.test.ts"].map(name => `backend/gateway/${name}`);

// OVH deploys a gateway pinned byte for byte. Apply the home readiness change
// in the home build and its tests without writing into the shared checkout.
export function withHomeGateway(build) {
  return withSourceOverlay("vidfetch-home-gateway", new URL("./gateway-readiness.patch", import.meta.url), files, build);
}
