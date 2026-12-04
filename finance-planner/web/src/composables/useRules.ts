import { useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";

import { ApiError } from "../services/apiClient";
import { ledgerDependentKeys, queryKeys, refreshQueries } from "../services/queryKeys";
import { createRule, deleteRule, fetchRules, updateRule } from "../services/rulesApi";
import type { RecurringRuleChanges } from "../types/recurring";

interface RuleUpdate {
    ruleId: number;
    changes: RecurringRuleChanges;
}

export function useRulesQuery() {
    return useQuery({
        queryKey: queryKeys.rules,
        queryFn: fetchRules,
    });
}

export function useRuleMutations() {
    const queryClient = useQueryClient();

    // Создание, правка и включение правила сразу начисляют наступившие даты, поэтому вместе с правилами устаревает учёт
    async function refreshRules(): Promise<void> {
        await refreshQueries(queryClient, [queryKeys.rules, ...ledgerDependentKeys]);
    }

    // Ответ 404 значит, что правило уже удалили в другой вкладке: список обновляется, как обещает docs/api.md
    async function refreshAfterMissing(error: Error): Promise<void> {
        if (error instanceof ApiError && error.code === "not_found") {
            await refreshRules();
        }
    }

    const createMutation = useMutation({
        mutationFn: createRule,
        onSuccess: refreshRules,
    });

    const updateMutation = useMutation({
        mutationFn: ({ ruleId, changes }: RuleUpdate) => updateRule(ruleId, changes),
        onSuccess: refreshRules,
        onError: refreshAfterMissing,
    });

    const deleteMutation = useMutation({
        mutationFn: deleteRule,
        onSuccess: refreshRules,
        onError: refreshAfterMissing,
    });

    return {
        createMutation,
        deleteMutation,
        updateMutation,
    };
}
