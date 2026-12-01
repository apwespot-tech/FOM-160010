import { describe, expect, it } from "vitest";

import { formatMonthName, formatMonthNameInText, isValidMonth, readMonthBounds, readMonthOfDate, shiftMonth } from "./months";

describe("isValidMonth", () => {
    it("accepts a month of the supported years", () => {
        expect(isValidMonth("2026-11")).toBe(true);
        expect(isValidMonth("2999-12")).toBe(true);
    });

    it("rejects a month that does not exist or lies outside the years", () => {
        expect(isValidMonth("2026-13")).toBe(false);
        expect(isValidMonth("2026-00")).toBe(false);
        expect(isValidMonth("9999-12")).toBe(false);
        expect(isValidMonth("2026-1")).toBe(false);
    });
});

describe("formatMonthNameInText", () => {
    it("writes the month in lower case for the middle of a phrase", () => {
        expect(formatMonthNameInText("2026-11")).toBe("ноябрь 2026");
    });

    it("leaves a month that does not exist as it is", () => {
        expect(formatMonthNameInText("2026-13")).toBe("2026-13");
    });
});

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
