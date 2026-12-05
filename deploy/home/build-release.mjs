import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { cp, readFile, unlink, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = new URL("../../", import.meta.url);
process.chdir(fileURLToPath(root));
const git = (...args) => execFileSync("git", args, { encoding: "utf8" }).trim();
const commit = git("rev-parse", "HEAD");
if (process.argv[2] === "--dry-run") {
  console.log("Construction de la release maison Linux x86_64 pour " + commit);
  process.exit(0);
}
git("diff", "--quiet");
git("diff", "--cached", "--quiet");
if (process.platform !== "linux" || process.arch !== "x64" || !process.version.startsWith("v22.")) {
  throw Error("Utiliser Node 22 sur Linux x86_64");
}
const fromOvh = process.argv[2] === "--from-ovh";
const out = resolve(process.argv[fromOvh ? 4 : 2] ?? join("build/home-releases", commit));
const node = (args, env = process.env) => execFileSync(process.execPath, args, { stdio: "inherit", env });

if (fromOvh) {
  const source = resolve(process.argv[3]);
  const original = JSON.parse(await readFile(join(source, "manifest.json"), "utf8"));
  if (original.release !== commit || original.platform !== "linux-x64" || original.node !== process.version) {
    throw Error("La release OVH doit correspondre au commit et à l’environnement de build maison");
  }
  await cp(source, out, { recursive: true, force: false, errorOnExist: true });
} else {
  node(["scripts/ovh/build-release.mjs", out], { ...process.env, VIDFETCH_RELEASE: commit });
}
const worker = "backend/vidfetch-public-worker.cjs";
const gateway = "backend/vidfetch-gateway.cjs";
await unlink(join(out, gateway));
node(["backend/gateway/build.mjs", join(out, gateway), "--home"]);
node(["backend/public-worker/build.mjs", join(out, worker)]);
node(["--check", join(out, gateway)]);
node(["--check", join(out, worker)]);
const manifestPath = join(out, "manifest.json");
const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
for (const file of ["backend/vidfetch-ovh.cjs", "backend/vidfetch-ovh.cjs.meta.json"]) {
  await unlink(join(out, file));
  delete manifest.files[file];
}
for (const file of [gateway, worker]) {
  manifest.files[file] = createHash("sha256").update(await readFile(join(out, file))).digest("hex");
}
await writeFile(manifestPath, JSON.stringify(manifest, null, 2) + "\n");
console.log("Release maison : " + out);
