import { build } from "esbuild";
import { access, mkdir } from "node:fs/promises";
import { dirname, resolve } from "node:path";
const output=resolve(process.argv[2]??`backend/artifacts/vidfetch-gateway-${Date.now()}.cjs`);
try { await access(output);throw new Error("Output already exists"); } catch(error) { if(error.code!=="ENOENT")throw error; }
await mkdir(dirname(output),{recursive:true});
const options={entryPoints:["backend/gateway/main.ts"],outfile:output,bundle:true,platform:"node",target:"node22",format:"cjs",logLevel:"warning"};
if (process.argv[3] === "--home") {
  const { withHomeGateway } = await import("../../deploy/home/gateway-overlay.mjs");
  await withHomeGateway(plugin => build({ ...options, plugins: [plugin] }));
} else {
  await build(options);
}
console.log("Gateway bundle created; no activation performed.");
