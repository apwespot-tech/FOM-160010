import { describe, expect, it } from "vitest";

import { formatMonthName, readMonthBounds, readMonthOfDate, shiftMonth } from "./months";

describe("readMonthOfDate", () => {
    it("keeps the year and the month of a date", () => {
        expect(readMonthOfDate("2026-11-30")).toBe("2026-11");
    });
});

describe("shiftMonth", () => {
    it("moves inside a year", () => {
        expect(shiftMonth("2026-11", 1)).toBe("2026-12");
        expect(shiftMonth("2026-11", -1)).toBe("2026-10");
    });

    it("crosses the year boundary in both directions", () => {
        expect(shiftMonth("2026-12", 1)).toBe("2027-01");
        expect(shiftMonth("2027-01", -1)).toBe("2026-12");
        expect(shiftMonth("2026-03", -15)).toBe("2024-12");
    });

    it("leaves a malformed month as it is", () => {
        expect(shiftMonth("ноябрь", 1)).toBe("ноябрь");
    });
});

describe("formatMonthName", () => {
    it("writes the month in words", () => {
        expect(formatMonthName("2026-11")).toBe("Ноябрь 2026");
        expect(formatMonthName("2027-01")).toBe("Январь 2027");
    });
});

describe("readMonthBounds", () => {
    it("ends each month on its last day", () => {
        expect(readMonthBounds("2026-11")).toEqual({ firstDay: "2026-11-01", lastDay: "2026-11-30" });
        expect(readMonthBounds("2026-12")).toEqual({ firstDay: "2026-12-01", lastDay: "2026-12-31" });
    });

    it("knows leap years", () => {
        expect(readMonthBounds("2028-02").lastDay).toBe("2028-02-29");
        expect(readMonthBounds("2027-02").lastDay).toBe("2027-02-28");
    });
});
