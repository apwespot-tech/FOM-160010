import { describe, expect, it } from "vitest";

import {
    buildAmountLabel,
    describeCurrencyName,
    describeCurrencyWithCode,
    describeExchangeDifference,
    isForeignCurrency,
    listCurrencyOptions,
} from "./currencies";
import { NON_BREAKING_SPACE } from "./money";
import type { ExchangeRate } from "../types/currencies";

function buildRate(currency: string): ExchangeRate {
    return { currency, date: "2026-12-05", nominal: 1, value: "1.0000" };
}

describe("currency names", () => {
    it("names a currency in Russian with a capital letter", () => {
        expect(describeCurrencyName("USD")).toBe("Доллар США");
    });

    it("keeps the code of a currency the browser does not know", () => {
        expect(describeCurrencyName("QQQ")).toBe("QQQ");
    });
});

describe("listCurrencyOptions", () => {
    it("puts the ruble first and the rest by name", () => {
        const options = listCurrencyOptions([buildRate("USD"), buildRate("CNY"), buildRate("EUR")]);
        const codes = options.map((option) => option.value);

        expect(codes).toEqual(["RUB", "USD", "EUR", "CNY"]);
        expect(options[0].label).toBe("Российский рубль (RUB)");
    });

    it("offers only the ruble before the first rates are loaded", () => {
        expect(listCurrencyOptions([]).map((option) => option.value)).toEqual(["RUB"]);
    });
});

describe("isForeignCurrency", () => {
    it("tells the ruble apart from other currencies", () => {
        expect(isForeignCurrency("RUB")).toBe(false);
        expect(isForeignCurrency("USD")).toBe(true);
    });
});

describe("buildAmountLabel", () => {
    it("names the currency of the chosen account", () => {
        expect(buildAmountLabel("USD")).toBe("Сумма, USD");
        expect(buildAmountLabel("RUB", "Зачислено")).toBe("Зачислено, ₽");
    });

    it("leaves the currency out until an account is chosen", () => {
        expect(buildAmountLabel(null)).toBe("Сумма");
    });
});

describe("describeExchangeDifference", () => {
    it("calls a positive difference a loss and shows it without a sign", () => {
        const expectedText = { isGain: false, label: "потеря на обмене", amountText: `190.56${NON_BREAKING_SPACE}₽` };

        expect(describeExchangeDifference("190.56")).toEqual(expectedText);
    });

    it("calls a negative difference a gain", () => {
        const expectedText = { isGain: true, label: "выгода от обмена", amountText: `50.00${NON_BREAKING_SPACE}₽` };

        expect(describeExchangeDifference("-50.00")).toEqual(expectedText);
    });

    it("has nothing to say about a zero difference", () => {
        expect(describeExchangeDifference("0.00")).toBeNull();
    });
});

describe("describeCurrencyWithCode", () => {
    it("puts the code in brackets after the name", () => {
        expect(describeCurrencyWithCode("USD")).toBe("Доллар США (USD)");
    });

    it("avoids double brackets when the name already has them", () => {
        expect(describeCurrencyWithCode("XDR")).toBe("СДР (специальные права заимствования), XDR");
    });
});
