import { mkdir, copyFile } from "node:fs/promises";
await mkdir("public/docs", { recursive: true });
for (const name of ["MODEL.md", "REFERENCES.md", "ROADMAP.md"]) {
  await copyFile("docs/" + name, "public/docs/" + name);
}

// Include the distributable font, library and dataset attribution notices.
await copyFile(
  "docs/THIRD-PARTY-NOTICES.md",
  "public/docs/THIRD-PARTY-NOTICES.md",
);
