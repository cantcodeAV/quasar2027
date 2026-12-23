// Builds the website into prebuilt/, which runs with Node.js alone (no npm install).
import { execSync } from "node:child_process";
import { cpSync, existsSync, rmSync } from "node:fs";

execSync("npx next build", { stdio: "inherit", env: { ...process.env, STANDALONE: "1" } });
rmSync("prebuilt", { recursive: true, force: true });
cpSync(".next/standalone", "prebuilt", { recursive: true, dereference: true });
cpSync(".next/static", "prebuilt/.next/static", { recursive: true });
if (existsSync("public")) cpSync("public", "prebuilt/public", { recursive: true });
// Image tools are built for one operating system, and this site does not resize images.
for (const name of ["@img", "sharp"]) rmSync(`prebuilt/node_modules/${name}`, { recursive: true, force: true });
