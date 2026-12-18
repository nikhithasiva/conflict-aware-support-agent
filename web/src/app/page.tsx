import { readFile } from "node:fs/promises";
import path from "node:path";

import { DemoApp } from "../components/DemoApp";
import type { WebBundle } from "../types/WebBundle";

async function loadBundle(): Promise<WebBundle> {
  const bundlePath = path.join(process.cwd(), "public", "data", "bundle.json");
  return JSON.parse(await readFile(bundlePath, "utf-8")) as WebBundle;
}

export default async function Page() {
  const bundle = await loadBundle();
  return <DemoApp bundle={bundle} />;
}
