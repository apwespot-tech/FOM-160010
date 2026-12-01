import { describe, expect, it } from "vitest";

import { calculateShare } from "./progress";

describe("calculateShare", () => {
    it("rounds the share down to whole percents", () => {
        expect(calculateShare("1999.99", "2000.00")).toBe(99);
        expect(calculateShare("500.00", "2000.00")).toBe(25);
    });

    it("stays between zero and one hundred", () => {
        expect(calculateShare("2500.00", "2000.00")).toBe(100);
        expect(calculateShare("-300.00", "2000.00")).toBe(0);
    });

    it("returns zero when there is nothing to divide by", () => {
        expect(calculateShare("100.00", "0.00")).toBe(0);
        expect(calculateShare("сто", "2000.00")).toBe(0);
    });
});
