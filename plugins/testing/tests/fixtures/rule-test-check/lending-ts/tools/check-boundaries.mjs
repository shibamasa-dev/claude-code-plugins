// Fails when a file under src/domain imports from src/http.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const dir = new URL("../src/domain/", import.meta.url).pathname;
const bad = readdirSync(dir)
  .filter((f) => f.endsWith(".ts"))
  .filter((f) => /from\s+["'][^"']*\/http\//.test(readFileSync(join(dir, f), "utf8")));
if (bad.length) {
  console.error(`src/domain imports src/http: ${bad.join(", ")}`);
  process.exit(1);
}
console.log("boundaries ok");
