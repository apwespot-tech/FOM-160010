import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { computed } from "vue";
import type { Ref } from "vue";

import { PREFETCHED_MONTH_CACHE_TIME_MS } from "./useAdjacentMonthsPrefetch";
import { queryKeys } from "../services/queryKeys";
import { fetchSummary } from "../services/summaryApi";
import type { SummaryPeriod } from "../types/planning";
import { readMonthBounds } from "../utils/months";

export function buildMonthPeriod(month: string): SummaryPeriod {
    const bounds = readMonthBounds(month);

    return { dateFrom: bounds.firstDay, dateTo: bounds.lastDay };
}

function buildSummaryKey(period: SummaryPeriod): readonly unknown[] {
    return [...queryKeys.summary, period];
}

export function useSummaryQuery(period: Ref<SummaryPeriod>) {
    // Период входит в ключ: при смене месяца сводка запрашивается заново, а цифры прежнего месяца под новым заголовком не остаются
    const queryKey = computed(() => buildSummaryKey(period.value));

    return useQuery({
        queryKey,
        queryFn: () => fetchSummary(period.value),
    });
}

// Предзагрузка кладёт сводку месяца в кэш под тем же ключом, что и useSummaryQuery
export function useSummaryPrefetch(): (month: string) => Promise<void> {
    const queryClient = useQueryClient();

    return (month: string) => {
        const period = buildMonthPeriod(month);

        return queryClient.prefetchQuery({
            queryKey: buildSummaryKey(period),
            queryFn: () => fetchSummary(period),
            gcTime: PREFETCHED_MONTH_CACHE_TIME_MS,
        });
    };
}
