import { execFileSync } from "node:child_process";
import { copyFile, mkdir, mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../../", import.meta.url));

export async function withSourceOverlay(name, patch, sources, build) {
  const stage = await mkdtemp(join(tmpdir(), `${name}-`));
  const files = new Set(sources);
  try {
    for (const file of files) {
      await mkdir(join(stage, dirname(file)), { recursive: true });
      await copyFile(join(root, file), join(stage, file));
    }
    execFileSync("git", ["apply", "--whitespace=error", fileURLToPath(patch)], { cwd: stage, stdio: "inherit" });
    return await build({
      name,
      setup(build) {
        build.onLoad({ filter: /\.ts$/ }, async args => {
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
