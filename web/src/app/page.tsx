import { readFile } from "node:fs/promises";
import path from "node:path";

import { DemoApp } from "../components/DemoApp";
import type { ActionsBundle } from "../types/ActionsBundle";
import type { WebBundle } from "../types/WebBundle";

async function loadData<Data>(filename: string): Promise<Data> {
  const dataPath = path.join(process.cwd(), "public", "data", filename);
  return JSON.parse(await readFile(dataPath, "utf-8")) as Data;
}

export default async function Page() {
  const bundle = await loadData<WebBundle>("bundle.json");
  const actions = await loadData<ActionsBundle>("actions.json");
  return <DemoApp bundle={bundle} actions={actions} />;
}
