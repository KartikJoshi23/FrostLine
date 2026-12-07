import { describe, expect, it } from "vitest";
import { answer } from "./api";

describe("where a result from the read-only API stands (GS6)", () => {
  it("tells ready, not ready and no answer apart", async () => {
    expect(await answer(async () => ({ data: { ready: true, data: 7 } }))).toEqual({
      data: 7,
      standing: "ready",
    });
    for (const data of [
      { ready: false, data: null },
      { ready: true, data: null },
    ]) {
      expect(await answer(async () => ({ data }))).toEqual({ data: null, standing: "not ready" });
    }
    // An error status leaves no data: openapi-fetch puts the body in `error` instead.
    expect(await answer(async () => ({}))).toEqual({ data: null, standing: "no answer" });
    expect(
      await answer(async () => {
        throw new Error("the API is not running");
      }),
    ).toEqual({ data: null, standing: "no answer" });
  });
});
