import { useMutation, useQueryClient } from "@tanstack/vue-query";

import { ApiError } from "../services/apiClient";
import { ledgerDependentKeys, refreshQueries } from "../services/queryKeys";
import { createTransfer, deleteTransfer } from "../services/transfersApi";

export function useTransferMutations() {
    const queryClient = useQueryClient();

    async function refreshLedger(): Promise<void> {
        await refreshQueries(queryClient, ledgerDependentKeys);
    }

    // Ответ 404 значит, что перевод уже удалили в другой вкладке: история обновляется, как обещает docs/api.md
    async function refreshAfterMissing(error: Error): Promise<void> {
        if (error instanceof ApiError && error.code === "not_found") {
            await refreshLedger();
        }
    }

    const createMutation = useMutation({
        mutationFn: createTransfer,
        onSuccess: refreshLedger,
    });

    const deleteMutation = useMutation({
        mutationFn: deleteTransfer,
        onSuccess: refreshLedger,
        onError: refreshAfterMissing,
    });

    return {
        createMutation,
        deleteMutation,
    };
}
