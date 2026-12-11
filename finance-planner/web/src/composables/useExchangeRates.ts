import { useQuery } from "@tanstack/vue-query";
import type { Ref } from "vue";

import { fetchExchangeRates } from "../services/exchangeRatesApi";
import { queryKeys } from "../services/queryKeys";

// Курсы меняются раз в день, поэтому список валют не перезапрашивается при каждом открытии диалога
const EXCHANGE_RATES_STALE_TIME_MS = 10 * 60 * 1000;

// Список нужен только открытой форме нового счёта: страница счетов без открытого диалога курсы не запрашивает
export function useExchangeRatesQuery(isNeeded: Ref<boolean>) {
    return useQuery({
        queryKey: queryKeys.exchangeRates,
        queryFn: fetchExchangeRates,
        staleTime: EXCHANGE_RATES_STALE_TIME_MS,
        enabled: isNeeded,
    });
}
