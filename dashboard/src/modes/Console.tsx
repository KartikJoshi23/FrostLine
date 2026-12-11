// Console mode (plan 7.3.1): the same panels in a grid, with filters and the system health panel,
// for daily use. No WebGL backdrop and no animation over 1.2 seconds.

import { ToggleGroup } from "radix-ui";
import { useEffect, useState } from "react";
import { Glass, SceneBoundary } from "../components/ui";
import { SCENES } from "../scenes";
import type { Group } from "../scenes/types";
import { SystemHealth } from "./SystemHealth";

const GROUPS: { value: Group; label: string }[] = [
  { value: "live", label: "Live" },
  { value: "results", label: "Results" },
  { value: "trial", label: "Trial" },
  { value: "evidence", label: "Evidence" },
];

// Rows of 12 columns with the health panel first: health 4 + live 8; freeze watch 12; then pairs.
const SPAN: Record<number, string> = {
  1: "xl:col-span-8",
  2: "xl:col-span-12",
  3: "xl:col-span-6",
  4: "xl:col-span-6",
  5: "xl:col-span-12",
  6: "xl:col-span-6",
  7: "xl:col-span-6",
  8: "xl:col-span-6",
  9: "xl:col-span-6",
  10: "xl:col-span-12",
};

export function Console() {
  const [groups, setGroups] = useState<Group[]>(GROUPS.map((g) => g.value));
  const shown = SCENES.filter((d) => groups.includes(d.group));
  useEffect(() => {
    document.title = "Console · FrostLine";
  }, []);
  return (
    <main className="console">
      <div className="backdrop backdrop-still" aria-hidden="true" />
      <div className="relative z-10 mb-4 flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-display text-3xl tracking-tight">Console</h1>
        <ToggleGroup.Root
          type="multiple"
          value={groups}
          onValueChange={(v) => setGroups(v as Group[])}
          aria-label="Show these panels"
          className="flex flex-wrap gap-1.5"
          data-own-keys=""
        >
          {GROUPS.map((g) => (
            <ToggleGroup.Item key={g.value} value={g.value} className="chip">
              {g.label}
            </ToggleGroup.Item>
          ))}
        </ToggleGroup.Root>
      </div>
      <div className="console-grid">
        <Glass className="p-5 xl:col-span-4" lift={false}>
          <SystemHealth />
        </Glass>
        {shown.map((def) => (
          <Glass key={def.id} className={`p-5 ${SPAN[def.id] ?? "xl:col-span-6"}`} lift={false}>
            <SceneBoundary def={def} variant="console">
              <def.Component def={def} variant="console" />
            </SceneBoundary>
          </Glass>
        ))}
      </div>
    </main>
  );
}
