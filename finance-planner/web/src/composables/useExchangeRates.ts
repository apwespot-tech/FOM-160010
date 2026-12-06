import { useQuery } from "@tanstack/vue-query";

import { fetchExchangeRates } from "../services/exchangeRatesApi";
import { queryKeys } from "../services/queryKeys";

// Курсы меняются раз в день, поэтому список валют не перезапрашивается при каждом открытии диалога
const EXCHANGE_RATES_STALE_TIME_MS = 10 * 60 * 1000;

export function useExchangeRatesQuery() {
    return useQuery({
        queryKey: queryKeys.exchangeRates,
        queryFn: fetchExchangeRates,
        staleTime: EXCHANGE_RATES_STALE_TIME_MS,
    });
}
