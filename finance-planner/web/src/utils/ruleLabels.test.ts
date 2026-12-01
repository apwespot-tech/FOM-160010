import { describe, expect, it } from "vitest";

import type { RecurringRule } from "../types/recurring";
import { NON_BREAKING_SPACE } from "./money";
import { collectRuleChanges, describeSchedule, listDayOptions } from "./ruleLabels";

const RULE: RecurringRule = {
    id: 1,
    name: "Аренда квартиры",
    accountId: 3,
    categoryId: 6,
    kind: "expense",
    amount: "35000.00",
    frequency: "monthly",
    day: 31,
    startDate: "2026-12-01",
    endDate: null,
    isActive: true,
    nextDate: "2026-12-31",
    createdAt: "2026-11-18T09:20:44Z",
};

describe("describeSchedule", () => {
    it("names the day of a monthly rule and warns about short months", () => {
        expect(describeSchedule("monthly", 5)).toBe(`Каждый месяц, 5${NON_BREAKING_SPACE}числа`);
        expect(describeSchedule("monthly", 31)).toBe(`Каждый месяц, 31${NON_BREAKING_SPACE}числа или в последний день короткого месяца`);
    });

    it("warns about short months only from the 29th", () => {
        expect(describeSchedule("monthly", 28)).toBe(`Каждый месяц, 28${NON_BREAKING_SPACE}числа`);
        expect(describeSchedule("monthly", 29)).toBe(`Каждый месяц, 29${NON_BREAKING_SPACE}числа или в последний день короткого месяца`);
    });

    it("names the week day of a weekly rule starting from Monday", () => {
        expect(describeSchedule("weekly", 1)).toBe("Каждую неделю, по понедельникам");
        expect(describeSchedule("weekly", 7)).toBe("Каждую неделю, по воскресеньям");
    });
});

describe("listDayOptions", () => {
    it("offers thirty one month days and seven week days", () => {
        expect(listDayOptions("monthly")).toHaveLength(31);
        expect(listDayOptions("weekly")[0]).toEqual({ value: 1, label: "Понедельник" });
        expect(listDayOptions("weekly")).toHaveLength(7);
    });
});

describe("collectRuleChanges", () => {
    const unchangedValues = { name: "Аренда квартиры", accountId: 3, categoryId: 6, amount: "35000.00", endDate: null };

    it("sends nothing when the form is unchanged", () => {
        expect(collectRuleChanges(RULE, unchangedValues)).toEqual({});
    });

    it("sends a cleared end date as null", () => {
        const endingRule = { ...RULE, endDate: "2027-12-31" };

        expect(collectRuleChanges(endingRule, unchangedValues)).toEqual({ endDate: null });
    });

    it("sends only the changed fields", () => {
        expect(collectRuleChanges(RULE, { ...unchangedValues, amount: "36000.00", endDate: "2027-12-31" })).toEqual({
            amount: "36000.00",
            endDate: "2027-12-31",
        });
    });
});
