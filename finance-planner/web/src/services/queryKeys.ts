import type { QueryClient } from "@tanstack/vue-query";

// Ключи запросов TanStack Query собраны в одном месте: по ним же после изменений помечаются устаревшими зависящие данные
export const queryKeys = {
    accounts: ["accounts"] as const,
    budgets: ["budgets"] as const,
    categories: ["categories"] as const,
    operations: ["operations"] as const,
};

type QueryKey = readonly string[];

// Операции и переводы меняют историю и балансы счетов, а вместе с ними всё, что из них считается
export const ledgerDependentKeys: readonly QueryKey[] = [queryKeys.operations, queryKeys.accounts, queryKeys.budgets];

// Удаление категории уносит её бюджеты, а новое название видно в истории операций
export const categoryDependentKeys: readonly QueryKey[] = [queryKeys.categories, queryKeys.budgets];

export async function refreshQueries(queryClient: QueryClient, keys: readonly QueryKey[]): Promise<void> {
    await Promise.all(keys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
}
