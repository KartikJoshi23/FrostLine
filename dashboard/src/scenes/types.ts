import type { ComponentType } from "react";

export type Variant = "story" | "console";
export type Group = "live" | "results" | "trial" | "evidence";

export interface SceneDef {
  id: number;
  title: string;
  source: string; // where its data comes from (plan 7.3.2)
  group: Group;
  results: boolean; // carries the standard sentence (plan 10.2)
  Component: ComponentType<SceneProps>;
}

export interface SceneProps {
  def: SceneDef;
  variant: Variant;
}
