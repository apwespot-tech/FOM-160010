import { describe, expect, it } from "vitest";

import type { Goal } from "../types/planning";
import { collectGoalChanges } from "./planningChanges";

const GOAL: Goal = {
    id: 1,
    name: "Отпуск",
    targetAmount: "120000.00",
    deadline: "2027-06-01",
    accountId: 5,
    savedAmount: "0.00",
    currentAmount: "30000.00",
    remainingAmount: "90000.00",
    progressPercent: 25,
    monthsLeft: 7,
    monthlyAmount: "12857.15",
    isReached: false,
    isOverdue: false,
    createdAt: "2026-11-18T09:15:02Z",
};

const UNCHANGED_VALUES = { name: "Отпуск", targetAmount: "120000.00", deadline: "2027-06-01", accountId: 5, savedAmount: "0.00" };

describe("collectGoalChanges", () => {
    it("sends nothing when the form is unchanged", () => {
        expect(collectGoalChanges(GOAL, UNCHANGED_VALUES)).toEqual({});
    });

    it("sends a null account to unlink it", () => {
        expect(collectGoalChanges(GOAL, { ...UNCHANGED_VALUES, accountId: null, savedAmount: "1000.00" })).toEqual({
            accountId: null,
            savedAmount: "1000.00",
        });
    });
});
