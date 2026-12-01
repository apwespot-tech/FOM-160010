import type { Budget, BudgetBody, BudgetInput, BudgetListBody, BudgetMonth, BudgetMonthBody } from "../types/planning";
import { requestJson } from "./apiClient";

const BUDGETS_ENDPOINT = "/api/budgets";
const COPY_ENDPOINT = "/api/budgets/copy";

function buildBudgetUrl(budgetId: number): string {
    return `${BUDGETS_ENDPOINT}/${budgetId}`;
}

export function toBudget(body: BudgetBody): Budget {
    return {
        id: body.id,
        categoryId: body.category_id,
        month: body.month,
        limitAmount: body.limit_amount,
        spentAmount: body.spent_amount,
        remainingAmount: body.remaining_amount,
        isExceeded: body.is_exceeded,
    };
}

export async function fetchBudgets(month: string): Promise<BudgetMonth> {
    const body = await requestJson<BudgetMonthBody>(BUDGETS_ENDPOINT, { query: { month } });

    return {
        month: body.month,
        items: body.items.map(toBudget),
    };
}

export async function createBudget(input: BudgetInput): Promise<Budget> {
    const body = await requestJson<BudgetBody>(BUDGETS_ENDPOINT, {
        method: "POST",
        body: { category_id: input.categoryId, month: input.month, limit_amount: input.limitAmount },
    });

    return toBudget(body);
}

export async function updateBudgetLimit(budgetId: number, limitAmount: string): Promise<Budget> {
    const body = await requestJson<BudgetBody>(buildBudgetUrl(budgetId), { method: "PATCH", body: { limit_amount: limitAmount } });

    return toBudget(body);
}

export async function deleteBudget(budgetId: number): Promise<void> {
    await requestJson<undefined>(buildBudgetUrl(budgetId), { method: "DELETE" });
}

export async function copyBudgets(sourceMonth: string, targetMonth: string): Promise<Budget[]> {
    const body = await requestJson<BudgetListBody>(COPY_ENDPOINT, {
        method: "POST",
        body: { source_month: sourceMonth, target_month: targetMonth },
    });

    return body.items.map(toBudget);
}
