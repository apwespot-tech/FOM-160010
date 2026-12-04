import { describe, expect, it } from "vitest";

import { calculatePercent, calculateShare } from "./progress";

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

describe("calculatePercent", () => {
    it("counts in whole cents, so binary fractions do not lower the share", () => {
        expect(calculatePercent("580.00", "2000.00")).toBe(29);
        expect(calculatePercent("1140.00", "2000.00")).toBe(57);
        expect(calculatePercent("1160.00", "2000.00")).toBe(58);
    });

    it("keeps the excess above one hundred for labels", () => {
        expect(calculatePercent("2500.00", "2000.00")).toBe(125);
        expect(calculatePercent("1999.99", "2000.00")).toBe(99);
    });

    it("does not go below zero and survives a zero limit", () => {
        expect(calculatePercent("-300.00", "2000.00")).toBe(0);
        expect(calculatePercent("100.00", "0.00")).toBe(0);
    });
});
