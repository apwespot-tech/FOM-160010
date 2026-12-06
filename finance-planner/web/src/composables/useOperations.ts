import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";
import { computed } from "vue";
import type { Ref } from "vue";

import { ApiError } from "../services/apiClient";
import { createOperation, deleteOperation, fetchOperations, updateOperation } from "../services/operationsApi";
import { ledgerDependentKeys, queryKeys, refreshQueries } from "../services/queryKeys";
import type { OperationChanges, OperationListParameters } from "../types/ledger";

interface OperationUpdate {
    operationId: number;
    changes: OperationChanges;
}

export function useOperationsQuery(parameters: Ref<OperationListParameters>) {
    // Параметры входят в ключ: смена фильтра или страницы сама запрашивает новый список,
    // а прежняя страница остаётся на экране, пока не пришла следующая. Сигнал отменяет запрос по прежним параметрам
    const queryKey = computed(() => [...queryKeys.operations, parameters.value]);

    return useQuery({
        queryKey,
        queryFn: ({ signal }) => fetchOperations(parameters.value, signal),
        placeholderData: keepPreviousData,
    });
}

export function useOperationMutations() {
    const queryClient = useQueryClient();

    async function refreshLedger(): Promise<void> {
        await refreshQueries(queryClient, ledgerDependentKeys);
    }

    // Ответ 404 значит, что операцию уже удалили в другой вкладке: список обновляется, как обещает docs/api.md
    async function refreshAfterMissing(error: Error): Promise<void> {
        if (error instanceof ApiError && error.code === "not_found") {
            await refreshLedger();
        }
    }

    const createMutation = useMutation({
        mutationFn: createOperation,
        onSuccess: refreshLedger,
    });

    const updateMutation = useMutation({
        mutationFn: ({ operationId, changes }: OperationUpdate) => updateOperation(operationId, changes),
        onSuccess: refreshLedger,
        onError: refreshAfterMissing,
    });

    const deleteMutation = useMutation({
        mutationFn: deleteOperation,
        onSuccess: refreshLedger,
        onError: refreshAfterMissing,
    });

    return {
        createMutation,
        deleteMutation,
        updateMutation,
    };
}
