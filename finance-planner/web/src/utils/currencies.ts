import type { CurrencyOption, ExchangeRate } from "../types/currencies";

export const ROUBLE_CURRENCY = "RUB";

// Названия валют сервер не хранит: их по-русски даёт сам браузер. Если код ему незнаком, остаётся код
const currencyNames = new Intl.DisplayNames(["ru"], { type: "currency", fallback: "code" });

export function describeCurrencyName(currencyCode: string): string {
    const name = currencyNames.of(currencyCode) ?? currencyCode;

    return name.charAt(0).toLocaleUpperCase("ru") + name.slice(1);
}

function buildCurrencyOption(currencyCode: string): CurrencyOption {
    const name = describeCurrencyName(currencyCode);

    return { value: currencyCode, label: `${name} (${currencyCode})` };
}

// Рубль первым, остальные валюты по названию: в форме счёта ищут валюту по названию, а не по коду
export function listCurrencyOptions(rates: ExchangeRate[]): CurrencyOption[] {
    const foreignCodes = rates.map((rate) => rate.currency).filter((currencyCode) => currencyCode !== ROUBLE_CURRENCY);
    const foreignOptions = foreignCodes.map(buildCurrencyOption);

    foreignOptions.sort((first, second) => first.label.localeCompare(second.label, "ru"));

    return [buildCurrencyOption(ROUBLE_CURRENCY), ...foreignOptions];
}

export function isForeignCurrency(currencyCode: string): boolean {
    return currencyCode !== ROUBLE_CURRENCY;
}
