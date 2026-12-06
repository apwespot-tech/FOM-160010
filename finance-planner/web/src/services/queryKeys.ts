import type { QueryClient } from "@tanstack/vue-query";

// Ключи запросов TanStack Query собраны в одном месте: по ним же после изменений помечаются устаревшими зависящие данные
export const queryKeys = {
    accounts: ["accounts"] as const,
    budgets: ["budgets"] as const,
    categories: ["categories"] as const,
    exchangeRates: ["exchangeRates"] as const,
    goals: ["goals"] as const,
    operations: ["operations"] as const,
    rules: ["recurringRules"] as const,
    summary: ["summary"] as const,
};

type QueryKey = readonly string[];

// Операции и переводы меняют историю и балансы счетов, а вместе с ними всё, что из них считается
export const ledgerDependentKeys: readonly QueryKey[] = [
    queryKeys.operations,
    queryKeys.accounts,
    queryKeys.budgets,
    queryKeys.goals,
    queryKeys.summary,
];

// Начальный остаток счёта меняет его баланс, а значит прогресс привязанной к нему цели и общий баланс сводки.
// Перенос счёта в архив выключает его периодические правила
export const accountDependentKeys: readonly QueryKey[] = [queryKeys.accounts, queryKeys.goals, queryKeys.summary, queryKeys.rules];

// Удаление категории уносит её бюджеты, а новое название приходит в сводке. Таблица операций берёт названия из списка
// категорий, поэтому сами операции перезапрашивать не нужно
export const categoryDependentKeys: readonly QueryKey[] = [queryKeys.categories, queryKeys.budgets, queryKeys.summary];

export async function refreshQueries(queryClient: QueryClient, keys: readonly QueryKey[]): Promise<void> {
    await Promise.all(keys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
}
