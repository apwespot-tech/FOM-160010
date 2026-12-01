import type { Goal, GoalBody, GoalChanges, GoalListBody, GoalValues } from "../types/planning";
import { requestJson } from "./apiClient";

const GOALS_ENDPOINT = "/api/goals";

function buildGoalUrl(goalId: number): string {
    return `${GOALS_ENDPOINT}/${goalId}`;
}

export function toGoal(body: GoalBody): Goal {
    return {
        id: body.id,
        name: body.name,
        targetAmount: body.target_amount,
        deadline: body.deadline,
        accountId: body.account_id,
        savedAmount: body.saved_amount,
        currentAmount: body.current_amount,
        remainingAmount: body.remaining_amount,
        progressPercent: body.progress_percent,
        monthsLeft: body.months_left,
        monthlyAmount: body.monthly_amount,
        isReached: body.is_reached,
        isOverdue: body.is_overdue,
        createdAt: body.created_at,
    };
}

export async function fetchGoals(): Promise<Goal[]> {
    const body = await requestJson<GoalListBody>(GOALS_ENDPOINT);

    return body.items.map(toGoal);
}

export async function createGoal(values: GoalValues): Promise<Goal> {
    const body = await requestJson<GoalBody>(GOALS_ENDPOINT, {
        method: "POST",
        body: {
            name: values.name,
            target_amount: values.targetAmount,
            deadline: values.deadline,
            account_id: values.accountId,
            saved_amount: values.savedAmount,
        },
    });

    return toGoal(body);
}

export async function updateGoal(goalId: number, changes: GoalChanges): Promise<Goal> {
    // В теле PATCH только изменённые поля. Счёт может прийти и как null: так цель отвязывается от счёта
    const requestBody: Record<string, string | number | null> = {};

    if (changes.name !== undefined) {
        requestBody.name = changes.name;
    }

    if (changes.targetAmount !== undefined) {
        requestBody.target_amount = changes.targetAmount;
    }

    if (changes.deadline !== undefined) {
        requestBody.deadline = changes.deadline;
    }

    if (changes.accountId !== undefined) {
        requestBody.account_id = changes.accountId;
    }

    if (changes.savedAmount !== undefined) {
        requestBody.saved_amount = changes.savedAmount;
    }

    const body = await requestJson<GoalBody>(buildGoalUrl(goalId), { method: "PATCH", body: requestBody });

    return toGoal(body);
}

export async function deleteGoal(goalId: number): Promise<void> {
    await requestJson<undefined>(buildGoalUrl(goalId), { method: "DELETE" });
}
