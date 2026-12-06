import type { CurrencyOption, ExchangeRate } from "../types/currencies";
import { describeCurrency, formatMoney, isZeroAmount } from "./money";

export const RUBLE_CURRENCY = "RUB";
const AMOUNT_LABEL = "Сумма";
const EXCHANGE_LOSS_LABEL = "Потеря на обмене";
const EXCHANGE_GAIN_LABEL = "Выгода от обмена";

// Названия валют сервер не хранит: их по-русски даёт сам браузер. Если код ему незнаком, остаётся код
const CURRENCY_NAME_FORMATTER = new Intl.DisplayNames(["ru"], { type: "currency", fallback: "code" });

export interface ExchangeDifferenceText {
    isGain: boolean;
    label: string;
    amountText: string;
}

export function describeCurrencyName(currencyCode: string): string {
    const name = CURRENCY_NAME_FORMATTER.of(currencyCode) ?? currencyCode;

    return name.charAt(0).toLocaleUpperCase("ru") + name.slice(1);
}

function buildCurrencyOption(currencyCode: string): CurrencyOption {
    const name = describeCurrencyName(currencyCode);

    return { value: currencyCode, label: `${name} (${currencyCode})` };
}

// Рубль первым, остальные валюты по названию: в форме счёта ищут валюту по названию, а не по коду
export function listCurrencyOptions(rates: ExchangeRate[]): CurrencyOption[] {
    const foreignCodes = rates.map((rate) => rate.currency).filter((currencyCode) => currencyCode !== RUBLE_CURRENCY);
    const foreignOptions = foreignCodes.map(buildCurrencyOption);

    foreignOptions.sort((first, second) => first.label.localeCompare(second.label, "ru"));

    return [buildCurrencyOption(RUBLE_CURRENCY), ...foreignOptions];
}

export function isForeignCurrency(currencyCode: string): boolean {
    return currencyCode !== RUBLE_CURRENCY;
}

// Пока счёт не выбран, валюта суммы ещё неизвестна, и подпись обходится без неё
export function buildAmountLabel(currencyCode: string | null, label: string = AMOUNT_LABEL): string {
    if (currencyCode === null) {
        return label;
    }

    return `${label}, ${describeCurrency(currencyCode)}`;
}

// Курсовая разница больше нуля при потере на обмене и меньше нуля при выгоде. Знак так часто читают наоборот, поэтому
// вместо него пишется слово, а сумма показывается без знака
export function describeExchangeDifference(exchangeDifference: string): ExchangeDifferenceText | null {
    if (isZeroAmount(exchangeDifference)) {
        return null;
    }

    const isGain = exchangeDifference.startsWith("-");
    const absoluteDifference = isGain ? exchangeDifference.slice(1) : exchangeDifference;
    const label = isGain ? EXCHANGE_GAIN_LABEL : EXCHANGE_LOSS_LABEL;

    return { isGain, label, amountText: formatMoney(absoluteDifference, RUBLE_CURRENCY) };
}
