import type { Goal, GoalChanges, GoalValues } from "../types/planning";

// В PATCH уходят только изменённые поля, чтобы правка не затёрла то, что за это время поменяли в другой вкладке
export function collectGoalChanges(goal: Goal, values: GoalValues): GoalChanges {
    const changes: GoalChanges = {};

    if (values.name !== goal.name) {
        changes.name = values.name;
    }

    if (values.targetAmount !== goal.targetAmount) {
        changes.targetAmount = values.targetAmount;
    }

    if (values.deadline !== goal.deadline) {
        changes.deadline = values.deadline;
    }

    if (values.accountId !== goal.accountId) {
        changes.accountId = values.accountId;
    }

    if (values.savedAmount !== goal.savedAmount) {
        changes.savedAmount = values.savedAmount;
    }

    return changes;
}
