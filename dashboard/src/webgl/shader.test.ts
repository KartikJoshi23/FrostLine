// The backdrop's shaders take their uniforms through useShader (Backdrop.tsx), never through the
// uniforms prop of a shaderMaterial element: R3F 9.8 copies each uniform handed over that way into a
// new object, so a number set later in useFrame never reached the GPU (PK2).

import { describe, expect, it } from "vitest";

const FILES = import.meta.glob(["../**/*.tsx"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

describe("shader uniforms", () => {
  it("are looked for in every component, the WebGL layer's among them", () => {
    expect(Object.keys(FILES)).toContain("./Backdrop.tsx");
    expect(Object.keys(FILES).length).toBeGreaterThan(10);
  });

  it("are never handed to R3F as a prop", () => {
    for (const [file, text] of Object.entries(FILES)) expect(text, file).not.toMatch(/uniforms=\{/);
  });
});
