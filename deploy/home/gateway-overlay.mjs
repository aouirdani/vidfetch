import { execFileSync } from "node:child_process";
import { copyFile, mkdir, mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../../", import.meta.url));
const patch = fileURLToPath(new URL("./gateway-readiness.patch", import.meta.url));
const files = new Set(["main.ts", "server.ts", "tests.test.ts"].map(name => `backend/gateway/${name}`));

// OVH deploys a gateway pinned byte for byte. Apply the home readiness change
// in the home build and its tests without writing into the shared checkout.
export async function withHomeGateway(build) {
  const stage = await mkdtemp(join(tmpdir(), "vidfetch-home-gateway-"));
  try {
    await mkdir(join(stage, "backend/gateway"), { recursive: true });
    for (const file of files) await copyFile(join(root, file), join(stage, file));
    execFileSync("git", ["apply", "--whitespace=error", patch], { cwd: stage, stdio: "inherit" });
    return await build({
      name: "vidfetch-home-gateway",
      setup(build) {
        build.onLoad({ filter: /[/\\]backend[/\\]gateway[/\\].+\.ts$/ }, async args => {
          const file = relative(root, args.path);
          if (!files.has(file)) return;
          return { contents: await readFile(join(stage, file), "utf8"), loader: "ts", resolveDir: dirname(args.path) };
        });
      },
    });
  } finally {
    await rm(stage, { recursive: true, force: true });
  }
}
