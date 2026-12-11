// three.js sends what it has to say through one function, which can be replaced. This one passes
// every message on to the browser's console as three.js would, but drops one notice nothing here
// can act on: @react-three/fiber 9.8.2, the newest release the 14-day rule allows on 11 December
// 2026, builds a THREE.Clock for every canvas, and three.js r183 and later warn that Clock is
// deprecated in favour of THREE.Timer. Fiber 10, still a beta, moves to Timer.

import * as THREE from "three";

export const DROPPED =
  "THREE.Clock: This module has been deprecated. Please use THREE.Timer instead.";

type Kind = "log" | "warn" | "error";

interface StackTrace {
  isStackTrace: true;
  getError: (message: string) => Error;
}

function isStackTrace(value: unknown): value is StackTrace {
  return typeof value === "object" && value !== null && "isStackTrace" in value;
}

/** What three.js prints, minus the one notice above. */
export function threeConsole(kind: Kind, message: string, ...params: unknown[]): void {
  if (kind === "warn" && message === DROPPED) return;
  const [first] = params;
  if (kind !== "log" && isStackTrace(first)) console[kind](first.getError(message));
  else console[kind](message, ...params);
}

THREE.setConsoleFunction(threeConsole);
