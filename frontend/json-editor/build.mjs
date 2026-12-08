import { readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { build } from "esbuild";

const output = "django_daisy/static/admin/fields/json-editor";
const result = await build({
    entryPoints: ["frontend/json-editor/codemirror.js"],
    outfile: join(output, "codemirror.bundle.js"),
    bundle: true,
    format: "esm",
    minify: true,
    metafile: true,
});

const bundledPackages = new Set();
for (const input of Object.keys(result.metafile.inputs)) {
    const packageStart = input.lastIndexOf("node_modules/");
    if (packageStart === -1) continue;
    const parts = input.slice(packageStart).split("/");
    bundledPackages.add(parts.slice(0, parts[1].startsWith("@") ? 3 : 2).join("/"));
}

const notices = await Promise.all([...bundledPackages].sort().map(async (path) => {
    const { name, version } = JSON.parse(await readFile(join(path, "package.json"), "utf8"));
    const license = await readFile(join(path, "LICENSE"), "utf8");
    return `${name} ${version}\n\n${license.trim()}`;
}));
await writeFile(join(output, "codemirror.LICENSE.txt"), notices.join("\n\n---\n\n") + "\n");
