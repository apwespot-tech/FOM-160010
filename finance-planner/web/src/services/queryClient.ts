import { MutationCache, QueryClient } from "@tanstack/vue-query";

import { ApiError } from "./apiClient";

const MAX_QUERY_RETRIES = 1;
const QUERY_STALE_TIME_MS = 30000;
const FIRST_SERVER_ERROR_STATUS = 500;

function shouldRetryQuery(failureCount: number, error: Error): boolean {
    // Ответ 4xx повтор не исправит, повторяется только сбой сети или сервера
    const isClientError = error instanceof ApiError && error.status !== null && error.status < FIRST_SERVER_ERROR_STATUS;

    if (isClientError) {
        return false;
    }

    return failureCount < MAX_QUERY_RETRIES;
}

export function refreshAfterLostResponse(queryClient: QueryClient, error: Error): void {
    // Ответ на изменение не пришёл, а сервер мог его записать: данные на странице перезапрашиваются,
    // чтобы перед повтором было видно, сохранилось ли изменение
    if (error instanceof ApiError && error.isOutcomeUnknown) {
        void queryClient.invalidateQueries();
    }
}

export function createQueryClient(): QueryClient {
    // Типы указаны явно: кэш изменений и клиент ссылаются друг на друга, и вывести их тип сам TypeScript не может
    const mutationCache: MutationCache = new MutationCache({
        onError: (error: Error): void => refreshAfterLostResponse(queryClient, error),
    });

    const queryClient: QueryClient = new QueryClient({
        mutationCache,
        defaultOptions: {
            queries: {
                retry: shouldRetryQuery,
                refetchOnWindowFocus: false,
                staleTime: QUERY_STALE_TIME_MS,
            },
            mutations: {
                retry: false,
            },
        },
    });

    return queryClient;
}
