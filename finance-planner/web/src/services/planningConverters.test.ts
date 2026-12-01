import { describe, expect, it } from "vitest";

import { toBudget } from "./budgetsApi";
import { toGoal } from "./goalsApi";

describe("toBudget", () => {
    it("renames the API fields and keeps the amounts as strings", () => {
        const body = {
            id: 7,
            category_id: 4,
            month: "2026-11",
            limit_amount: "3000.00",
            spent_amount: "3500.00",
            remaining_amount: "-500.00",
            is_exceeded: true,
        };

        expect(toBudget(body)).toEqual({
            id: 7,
            categoryId: 4,
            month: "2026-11",
            limitAmount: "3000.00",
            spentAmount: "3500.00",
            remainingAmount: "-500.00",
            isExceeded: true,
        });
    });
});

describe("toGoal", () => {
    it("keeps a goal without an account and its progress", () => {
        const body = {
            id: 3,
            name: "Отпуск",
            target_amount: "120000.00",
            deadline: "2027-06-01",
            account_id: null,
            saved_amount: "30000.00",
            current_amount: "30000.00",
            remaining_amount: "90000.00",
            progress_percent: 25,
            months_left: 6,
            monthly_amount: "15000.00",
            is_reached: false,
            is_overdue: false,
            created_at: "2026-11-21T09:00:00Z",
        };

        const goal = toGoal(body);

        expect(goal.accountId).toBeNull();
        expect(goal.progressPercent).toBe(25);
        expect(goal.monthlyAmount).toBe("15000.00");
        expect(goal.createdAt).toBe("2026-11-21T09:00:00Z");
    });
});
