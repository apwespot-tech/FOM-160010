import { describe, expect, it } from "vitest";

import type { Account } from "../types/ledger";
import { describeAccountChoice, describeAccountWithBalance, listActiveAccountOptions } from "./accountOptions";
import { NON_BREAKING_SPACE } from "./money";

function buildAccount(id: number, name: string, isArchived: boolean = false): Account {
    return {
        id,
        name,
        kind: "card",
        currency: "RUB",
        initialBalance: "0.00",
        balance: "15000.50",
        balanceRub: "15000.50",
        rateDate: null,
        isArchived,
        createdAt: "2026-11-27T08:00:00Z",
    };
}

const ACCOUNTS = [buildAccount(1, "Карта"), buildAccount(2, "Копилка"), buildAccount(3, "Старая карта", true)];

describe("describeAccountWithBalance", () => {
    it("adds the formatted balance to the name", () => {
        expect(describeAccountWithBalance(ACCOUNTS[0])).toBe(`Карта, 15${NON_BREAKING_SPACE}000.50${NON_BREAKING_SPACE}₽`);
    });
});

describe("describeAccountChoice", () => {
    it("names the currency of a foreign account and marks the archive", () => {
        const dollarAccount = { ...buildAccount(4, "Доллары", true), currency: "USD" };

        expect(describeAccountChoice(ACCOUNTS[0])).toBe("Карта");
        expect(describeAccountChoice(ACCOUNTS[2])).toBe("Старая карта (в архиве)");
        expect(describeAccountChoice(dollarAccount)).toBe("Доллары (USD, в архиве)");
    });
});

describe("listActiveAccountOptions", () => {
    it("leaves out archived accounts", () => {
        expect(listActiveAccountOptions(ACCOUNTS).map((option) => option.value)).toEqual([1, 2]);
    });

    it("leaves out the account chosen in the other field", () => {
        expect(listActiveAccountOptions(ACCOUNTS, 1).map((option) => option.value)).toEqual([2]);
    });
});
