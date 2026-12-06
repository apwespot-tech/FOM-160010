import type { ExchangeRate, ExchangeRateListBody } from "../types/currencies";
import { requestJson } from "./apiClient";

const EXCHANGE_RATES_ENDPOINT = "/api/exchange-rates";

// Без даты API отдаёт последний загруженный курс каждой валюты: этого хватает и списку валют, и подписи к курсу
export async function fetchExchangeRates(): Promise<ExchangeRate[]> {
    const body = await requestJson<ExchangeRateListBody>(EXCHANGE_RATES_ENDPOINT);

    return body.items.map((item) => ({ currency: item.currency, date: item.date, nominal: item.nominal, value: item.value }));
}
