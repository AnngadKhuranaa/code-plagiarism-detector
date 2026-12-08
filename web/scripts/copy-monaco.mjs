// Self-host Monaco. The default loader pulls the editor from a public CDN; student code
// would still stay local, but every page view would call a third party and the app
// would break offline. Copy the minified AMD build into public/ and point the loader there.
import { cpSync, existsSync, mkdirSync, rmSync } from "node:fs";

const source = "node_modules/monaco-editor/min/vs";
const target = "public/monaco/vs";
if (!existsSync(source)) {
  console.error("monaco-editor is not installed; run `npm install` first.");
  process.exit(1);
}
rmSync(target, { recursive: true, force: true });
mkdirSync("public/monaco", { recursive: true });
cpSync(source, target, { recursive: true });
console.log(`Copied Monaco to ${target}`);
