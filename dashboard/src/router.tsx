// Scenes in the address bar (plan 7.3.4: TanStack Router). "/" is story mode (?scene=1 to 10);
// "/console" is console mode.

import { createRootRoute, createRoute, createRouter, Outlet } from "@tanstack/react-router";
import { Tooltip } from "radix-ui";
import { useLiveStream } from "./lib/live";
import { Console } from "./modes/Console";
import { StatusBar } from "./modes/StatusBar";
import { Story } from "./modes/Story";
import { toScene } from "./scenes";

function Shell() {
  useLiveStream();
  return (
    <Tooltip.Provider delayDuration={120}>
      <StatusBar />
      <Outlet />
      <div className="grain" aria-hidden="true" />
    </Tooltip.Provider>
  );
}

const rootRoute = createRootRoute({ component: Shell });

const storyRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/",
  validateSearch: (search: Record<string, unknown>): { scene: number } => ({
    scene: toScene(search.scene),
  }),
  component: Story,
});

const consoleRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/console",
  component: Console,
});

export const router = createRouter({
  routeTree: rootRoute.addChildren([storyRoute, consoleRoute]),
});

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
