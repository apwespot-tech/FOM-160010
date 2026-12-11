import { useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";
import { computed } from "vue";
import type { Ref } from "vue";

import { PREFETCHED_MONTH_CACHE_TIME_MS } from "./useAdjacentMonthsPrefetch";
import { ApiError } from "../services/apiClient";
import { copyBudgets, createBudget, deleteBudget, fetchBudgets, updateBudgetLimit } from "../services/budgetsApi";
import { queryKeys, refreshQueries } from "../services/queryKeys";

interface BudgetLimitChange {
    budgetId: number;
    limitAmount: string;
}

interface BudgetCopy {
    sourceMonth: string;
    targetMonth: string;
}

function buildBudgetsKey(month: string): readonly unknown[] {
    return [...queryKeys.budgets, month];
}

export function useBudgetsQuery(month: Ref<string>) {
    // Месяц входит в ключ: при смене месяца список запрашивается заново, а уже открытые месяцы берутся из кэша
    const queryKey = computed(() => buildBudgetsKey(month.value));

    return useQuery({
        queryKey,
        queryFn: () => fetchBudgets(month.value),
    });
}

// Предзагрузка кладёт бюджеты месяца в кэш под тем же ключом, что и useBudgetsQuery
export function useBudgetsPrefetch(): (month: string) => Promise<void> {
    const queryClient = useQueryClient();

    return (month: string) => queryClient.prefetchQuery({
        queryKey: buildBudgetsKey(month),
        queryFn: () => fetchBudgets(month),
        gcTime: PREFETCHED_MONTH_CACHE_TIME_MS,
    });
}

export function useBudgetMutations() {
    const queryClient = useQueryClient();

    // Бюджеты месяца видны и в сводке, поэтому она устаревает вместе с ними
    async function refreshBudgets(): Promise<void> {
        await refreshQueries(queryClient, [queryKeys.budgets, queryKeys.summary]);
    }

    // Ответ 404 значит, что бюджет уже удалили в другой вкладке: список обновляется, как обещает docs/api.md
    async function refreshAfterMissing(error: Error): Promise<void> {
        if (error instanceof ApiError && error.code === "not_found") {
            await refreshBudgets();
        }
    }

    const createMutation = useMutation({
        mutationFn: createBudget,
        onSuccess: refreshBudgets,
    });

    const updateMutation = useMutation({
        mutationFn: ({ budgetId, limitAmount }: BudgetLimitChange) => updateBudgetLimit(budgetId, limitAmount),
        onSuccess: refreshBudgets,
        onError: refreshAfterMissing,
    });

    const deleteMutation = useMutation({
        mutationFn: deleteBudget,
        onSuccess: refreshBudgets,
        onError: refreshAfterMissing,
    });

    const copyMutation = useMutation({
        mutationFn: ({ sourceMonth, targetMonth }: BudgetCopy) => copyBudgets(sourceMonth, targetMonth),
        onSuccess: refreshBudgets,
    });

    return {
        copyMutation,
        createMutation,
        deleteMutation,
        updateMutation,
    };
}
