const fs = require("node:fs");
const vm = require("node:vm");

const path = require("node:path");
const pages = ["index.html", "gcd-certificate.html", "integer-equation.html", "two-congruence-solver.html"];
let parsed = 0;
for (const page of pages) {
  const html = fs.readFileSync(path.join(__dirname, "..", "ui", "prototype", page), "utf8");
  for (const match of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
    const attributes = match[1];
    const type = attributes.match(/\btype\s*=\s*["']([^"']+)["']/i)?.[1]?.toLowerCase();
    if (/\bsrc\s*=/.test(attributes) || (type && !["text/javascript", "application/javascript", "module"].includes(type))) continue;
    try {
      new vm.Script(match[2], { filename: `${page}-inline-script-${parsed + 1}.js` });
      parsed++;
    } catch (error) {
      process.stderr.write(`${page} inline script ${parsed + 1} failed to parse: ${error.stack}\n`);
      process.exitCode = 1;
      break;
    }
  }
  if (process.exitCode === 1) break;
}
if (process.exitCode !== 1) {
  if (parsed === 0) throw new Error("No inline JavaScript block was checked.");
  process.stdout.write(`PASS parsed ${parsed} inline JavaScript block(s)\n`);
}
