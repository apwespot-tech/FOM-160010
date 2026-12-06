import { describe, expect, it } from "vitest";

import { describeCurrencyName, isForeignCurrency, listCurrencyOptions } from "./currencies";

function buildRate(currency: string) {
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
    it("puts the rouble first and the rest by name", () => {
        const options = listCurrencyOptions([buildRate("USD"), buildRate("CNY"), buildRate("EUR")]);
        const codes = options.map((option) => option.value);

        expect(codes).toEqual(["RUB", "USD", "EUR", "CNY"]);
        expect(options[0].label).toBe("Российский рубль (RUB)");
    });

    it("offers only the rouble before the first rates are loaded", () => {
        expect(listCurrencyOptions([]).map((option) => option.value)).toEqual(["RUB"]);
    });
});

describe("isForeignCurrency", () => {
    it("tells the rouble apart from other currencies", () => {
        expect(isForeignCurrency("RUB")).toBe(false);
        expect(isForeignCurrency("USD")).toBe(true);
    });
});
