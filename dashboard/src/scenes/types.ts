import type { LucideIcon } from "lucide-react";
import type { ComponentType } from "react";

// "story" is a view as it stands on a page under the nav bar (the name is the plan's: 7.3.1 called
// the full-screen layout story mode). "console" is the view's panel in the console's grid.
export type Variant = "story" | "console";
export type Group = "live" | "results" | "trial" | "evidence";

/** One of the ten views of plan 7.3.2. */
export interface SceneDef {
  id: number; // its place in the plan's list (7.3.2)
  title: string;
  icon: LucideIcon; // beside its title when it shares a page
  source: string; // where its data comes from (plan 7.3.2)
  group: Group;
  results: boolean; // carries the standard sentence (plan 10.2)
  Component: ComponentType<SceneProps>;
}

export interface SceneProps {
  def: SceneDef;
  variant: Variant;
}

/** A page of the nav bar: one view, or two that answer one question side by side (Prem, 10
 * December: six pages, not ten). */
export interface PageDef {
  n: number; // its place in the nav bar, 1 to 6
  path: string; // its address: "/" for the live page
  name: string; // its name in the nav bar
  title: string; // its heading; a page of one view takes the view's title
  lead?: string; // one line under the heading, on a page of two views
  icon: LucideIcon;
  scenes: [SceneDef] | [SceneDef, SceneDef];
  layout: string; // the class that sets how its views stand (styles.css)
}
