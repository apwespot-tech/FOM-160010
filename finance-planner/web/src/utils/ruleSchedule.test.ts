import { describe, expect, it } from "vitest";

import { isPlanDate, isTodayFirstPlanDate, readIsoWeekDay } from "./ruleSchedule";

// Месяцы в Date считаются с нуля: 10 значит ноябрь
const SATURDAY_NOVEMBER_21 = new Date(2026, 10, 21);
const SUNDAY_NOVEMBER_22 = new Date(2026, 10, 22);
const NOVEMBER_30 = new Date(2026, 10, 30);
const FEBRUARY_28 = new Date(2027, 1, 28);
const LEAP_FEBRUARY_29 = new Date(2028, 1, 29);

describe("readIsoWeekDay", () => {
    it("counts days from Monday", () => {
        expect(readIsoWeekDay(SATURDAY_NOVEMBER_21)).toBe(6);
        expect(readIsoWeekDay(SUNDAY_NOVEMBER_22)).toBe(7);
    });
});

describe("isPlanDate", () => {
    it("matches the day of a monthly rule", () => {
        expect(isPlanDate("monthly", 21, SATURDAY_NOVEMBER_21)).toBe(true);
        expect(isPlanDate("monthly", 20, SATURDAY_NOVEMBER_21)).toBe(false);
    });

    it("moves days missing in a short month to its last day", () => {
        expect(isPlanDate("monthly", 31, NOVEMBER_30)).toBe(true);
        expect(isPlanDate("monthly", 30, FEBRUARY_28)).toBe(true);
        expect(isPlanDate("monthly", 28, FEBRUARY_28)).toBe(true);
        expect(isPlanDate("monthly", 29, LEAP_FEBRUARY_29)).toBe(true);
        expect(isPlanDate("monthly", 28, LEAP_FEBRUARY_29)).toBe(false);
    });

    it("matches the week day of a weekly rule", () => {
        expect(isPlanDate("weekly", 6, SATURDAY_NOVEMBER_21)).toBe(true);
        expect(isPlanDate("weekly", 7, SATURDAY_NOVEMBER_21)).toBe(false);
    });
});

describe("isTodayFirstPlanDate", () => {
    it("is true when the rule has started and today is its day", () => {
        expect(isTodayFirstPlanDate("monthly", 21, SATURDAY_NOVEMBER_21, null, SATURDAY_NOVEMBER_21)).toBe(true);
        expect(isTodayFirstPlanDate("weekly", 6, new Date(2026, 5, 1), null, SATURDAY_NOVEMBER_21)).toBe(true);
    });

    it("is false before the start, after the end and on other days", () => {
        expect(isTodayFirstPlanDate("monthly", 21, SUNDAY_NOVEMBER_22, null, SATURDAY_NOVEMBER_21)).toBe(false);
        expect(isTodayFirstPlanDate("monthly", 21, new Date(2026, 5, 1), new Date(2026, 10, 20), SATURDAY_NOVEMBER_21)).toBe(false);
        expect(isTodayFirstPlanDate("monthly", 5, new Date(2026, 5, 1), null, SATURDAY_NOVEMBER_21)).toBe(false);
    });
});
