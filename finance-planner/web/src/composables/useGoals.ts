import { useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";

import { ApiError } from "../services/apiClient";
import { createGoal, deleteGoal, fetchGoals, updateGoal } from "../services/goalsApi";
import { queryKeys, refreshQueries } from "../services/queryKeys";
import type { GoalChanges } from "../types/planning";

interface GoalUpdate {
    goalId: number;
    changes: GoalChanges;
}

export function useGoalsQuery() {
    return useQuery({
        queryKey: queryKeys.goals,
        queryFn: fetchGoals,
    });
}

export function useGoalMutations() {
    const queryClient = useQueryClient();

    // Цели видны на своей странице и в сводке. Баланс и список счетов от цели не меняются, поэтому счета не перезапрашиваются
    async function refreshGoals(): Promise<void> {
        await refreshQueries(queryClient, [queryKeys.goals, queryKeys.summary]);
    }

    // Ответ 404 значит, что цель уже удалили в другой вкладке: список обновляется, как обещает docs/api.md
    async function refreshAfterMissing(error: Error): Promise<void> {
        if (error instanceof ApiError && error.code === "not_found") {
            await refreshGoals();
        }
    }

    const createMutation = useMutation({
        mutationFn: createGoal,
        onSuccess: refreshGoals,
    });

    const updateMutation = useMutation({
        mutationFn: ({ goalId, changes }: GoalUpdate) => updateGoal(goalId, changes),
        onSuccess: refreshGoals,
        onError: refreshAfterMissing,
    });

    const deleteMutation = useMutation({
        mutationFn: deleteGoal,
        onSuccess: refreshGoals,
        onError: refreshAfterMissing,
    });

    return {
        createMutation,
        deleteMutation,
        updateMutation,
    };
}
