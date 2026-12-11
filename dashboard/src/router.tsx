// Pages in the address bar (plan 7.3.4: TanStack Router). Each page of the nav bar has its own
// address ("/" for the live page, "/timing" and so on, from scenes/index.ts), under one layout that
// keeps the WebGL backdrop from page to page; "/console" is console mode. An old link from story
// mode (?scene=N, until 10 December) is sent on to the page that shows that view.

import {
  createRootRoute,
  createRoute,
  createRouter,
  Navigate,
  Outlet,
  redirect,
} from "@tanstack/react-router";
import { Tooltip } from "radix-ui";
import { useLiveStream } from "./lib/live";
import { Console } from "./modes/Console";
import { Header } from "./modes/Header";
import { Page, PagesLayout } from "./modes/Pages";
import { PAGES, pageOfScene } from "./scenes";
import type { PageDef } from "./scenes/types";

function Shell() {
  useLiveStream();
  return (
    <Tooltip.Provider delayDuration={120}>
      <Header />
      <Outlet />
      <div className="grain" aria-hidden="true" />
    </Tooltip.Provider>
  );
}

const rootRoute = createRootRoute({
  component: Shell,
  // An address that names no page opens the live page.
  notFoundComponent: () => <Navigate to="/" replace />,
});

const pagesRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: "pages",
  component: PagesLayout,
});

const [first, ...rest] = PAGES as [PageDef, ...PageDef[]];

const homeRoute = createRoute({
  getParentRoute: () => pagesRoute,
  path: "/",
  validateSearch: (search: Record<string, unknown>): { scene?: unknown } =>
    search.scene === undefined ? {} : { scene: search.scene },
  beforeLoad: ({ search }) => {
    if (search.scene !== undefined)
      throw redirect({ to: pageOfScene(search.scene).path, replace: true });
  },
  component: () => <Page page={first} />,
});

const pageRoutes = rest.map((page) =>
  createRoute({
    getParentRoute: () => pagesRoute,
    path: page.path,
    component: () => <Page page={page} />,
  }),
);

const consoleRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/console",
  component: Console,
});

export const router = createRouter({
  routeTree: rootRoute.addChildren([
    pagesRoute.addChildren([homeRoute, ...pageRoutes]),
    consoleRoute,
  ]),
});

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
