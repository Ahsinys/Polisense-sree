import { describe, expect, it } from "vitest";

import { calculateRequest, signedChangePercent } from "./whatIf.js";

describe("signed change percent", () => {
  it("keeps an increase positive", () => {
    expect(signedChangePercent(10, "increase")).toBe(10);
    expect(calculateRequest(10, "increase")).toEqual({ change_percent: 10 });
  });

  it("turns a decrease into a negative percent before the API call", () => {
    expect(signedChangePercent(10, "decrease")).toBe(-10);
    expect(calculateRequest(15, "decrease")).toEqual({ change_percent: -15 });
  });

  it("uses the slider ends and keeps zero unsigned", () => {
    expect(calculateRequest(0, "increase")).toEqual({ change_percent: 0 });
    expect(calculateRequest(0, "decrease")).toEqual({ change_percent: 0 });
    expect(calculateRequest(50, "increase")).toEqual({ change_percent: 50 });
    expect(calculateRequest(50, "decrease")).toEqual({ change_percent: -50 });
  });
});
