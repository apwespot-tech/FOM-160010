import { useQuery } from "@tanstack/vue-query";
import { computed } from "vue";
import type { Ref } from "vue";

import { queryKeys } from "../services/queryKeys";
import { fetchSummary } from "../services/summaryApi";
import type { SummaryPeriod } from "../types/planning";

export function useSummaryQuery(period: Ref<SummaryPeriod>) {
    // Период входит в ключ: при смене месяца сводка запрашивается заново, а цифры прежнего месяца под новым заголовком не остаются
    const queryKey = computed(() => [...queryKeys.summary, period.value]);

    return useQuery({
        queryKey,
        queryFn: () => fetchSummary(period.value),
    });
}
