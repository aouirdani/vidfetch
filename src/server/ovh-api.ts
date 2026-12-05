import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { request } from "node:http";
import { mediaConfiguration } from "./media-config";
import { internalGatewayReady } from "./internal-admission";
export { fetchInfoPOST, downloadGET, downloadPOST } from "./unavailable-api";
function release() { try { return JSON.parse(readFileSync(resolve(process.cwd(), "../manifest.json"), "utf8")).release; } catch { return "development"; } }
let probe: { expires: number; result: Promise<boolean> } | undefined;
function engineReady(): Promise<boolean> {
  if (probe && probe.expires > Date.now()) return probe.result;
  const result = new Promise<boolean>(resolve => {
    const req = request({ hostname: "127.0.0.1", port: 8788, path: "/api/health", headers: { Host: "127.0.0.1:8788" } }, res => {
      let body = "";
      res.on("data", chunk => { body += chunk.toString(); if (body.length > 32768) req.destroy(); });
      res.on("error", () => resolve(false));
      res.on("end", () => { try { const health = JSON.parse(body); resolve(res.statusCode === 200 && health.ok === true && health.engine?.isolationProfile === "vidfetch-uid-nft-v1"); } catch { resolve(false); } });
    });
    const timer = setTimeout(() => req.destroy(), 1500);
    req.on("error", () => resolve(false)); req.on("close", () => clearTimeout(timer)); req.end();
  });
  probe = { expires: Date.now() + 2000, result }; return result;
}
/** Frontend remains usable when downloads are unavailable; probes stay internal. */
export async function healthGET(request?: Request) {
  const config = mediaConfiguration(process.env, request?.headers.get("host"));
  const ready = !!config && (process.env.VIDFETCH_HOME_ADMISSION_SOCKET === "1" || await engineReady())
    && await internalGatewayReady(config.gatewayOrigin, config.key);
  return Response.json({ ok: true, service: "VidFetch", frontend: { ready: true }, release: release(), downloads: { available: ready } }, { headers: { "Cache-Control": "no-store" } });
}
