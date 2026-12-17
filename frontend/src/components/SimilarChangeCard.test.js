import { describe, expect, it } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import SimilarChangeCard, {
  formatSignedPercent,
  monthInWords,
} from "./SimilarChangeCard.jsx";

describe("SimilarChangeCard helpers", () => {
  it("formats a month key in words", () => {
    expect(monthInWords("2026-03")).toBe("March 2026");
    expect(monthInWords("2019-07")).toBe("July 2019");
  });

  it("adds a percent sign to the change", () => {
    expect(formatSignedPercent("10.00")).toBe("10%");
    expect(formatSignedPercent("-2.50")).toBe("-2.5%");
  });
});

describe("SimilarChangeCard", () => {
  it("shows the past month and CPI changes when found", () => {
    const html = renderToStaticMarkup(
      createElement(SimilarChangeCard, {
        similar: {
          found: true,
          month: "2026-03",
          petrol_change_pct: "8.50",
          transport_cpi_change_pct: "2.10",
          food_cpi_change_pct: "1.40",
          message: "",
        },
      }),
    );
    expect(html).toContain("Last similar petrol change");
    expect(html).toContain("March 2026");
    expect(html).toContain("8.5%");
    expect(html).toContain("2.1%");
    expect(html).toContain("1.4%");
    expect(html).toContain("It is not a forecast.");
  });

  it("shows the not-found message", () => {
    const html = renderToStaticMarkup(
      createElement(SimilarChangeCard, {
        similar: {
          found: false,
          message: "No similar past change in the data",
        },
      }),
    );
    expect(html).toContain("Last similar petrol change");
    expect(html).toContain("No similar past change in the data");
    expect(html).not.toContain("It is not a forecast.");
  });

  it("renders nothing when there is no similar payload", () => {
    const html = renderToStaticMarkup(
      createElement(SimilarChangeCard, { similar: null }),
    );
    expect(html).toBe("");
  });
});
