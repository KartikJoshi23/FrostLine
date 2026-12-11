import * as THREE from "three";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DROPPED, threeConsole } from "./console";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("what three.js prints", () => {
  it("is routed through our function once the module loads", () => {
    expect(THREE.getConsoleFunction()).toBe(threeConsole);
  });

  it("drops only the notice that Clock is deprecated, which fiber 9 builds for every canvas", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    new THREE.Clock();
    expect(warn).not.toHaveBeenCalled();
    threeConsole("warn", DROPPED);
    expect(warn).not.toHaveBeenCalled();
  });

  it("passes every other warning, error and line on as three.js would", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const log = vi.spyOn(console, "log").mockImplementation(() => {});
    threeConsole("warn", "THREE.WebGLRenderer: Context Lost.");
    threeConsole("warn", `${DROPPED} `);
    threeConsole("error", "THREE.WebGLProgram: Shader Error", 1282);
    threeConsole("log", "THREE.WebGLRenderer: Context Restored.");
    expect(warn.mock.calls).toEqual([["THREE.WebGLRenderer: Context Lost."], [`${DROPPED} `]]);
    expect(error.mock.calls).toEqual([["THREE.WebGLProgram: Shader Error", 1282]]);
    expect(log.mock.calls).toEqual([["THREE.WebGLRenderer: Context Restored."]]);
  });

  it("turns a TSL stack trace into an error, as three.js does", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const made = new Error("THREE.TSL: bad node");
    threeConsole("error", "THREE.TSL: bad node", { isStackTrace: true, getError: () => made });
    expect(error).toHaveBeenCalledWith(made);
  });
});
