import type { Summary, SummaryBody, SummaryPeriod } from "../types/planning";
import { requestJson } from "./apiClient";
import { toBudget } from "./budgetsApi";
import { toGoal } from "./goalsApi";

const SUMMARY_ENDPOINT = "/api/summary";

export async function fetchSummary(period: SummaryPeriod): Promise<Summary> {
    const body = await requestJson<SummaryBody>(SUMMARY_ENDPOINT, { query: { date_from: period.dateFrom, date_to: period.dateTo } });

    return {
        dateFrom: body.date_from,
        dateTo: body.date_to,
        totalBalance: body.total_balance,
        incomeTotal: body.income_total,
        expenseTotal: body.expense_total,
        expensesByCategory: body.expenses_by_category.map((item) => ({ categoryId: item.category_id, amount: item.amount })),
        exchangeDifference: body.exchange_difference,
        budgets: body.budgets.map(toBudget),
        goals: body.goals.map(toGoal),
    };
}
