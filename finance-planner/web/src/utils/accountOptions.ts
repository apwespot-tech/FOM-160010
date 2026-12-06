import type { Account } from "../types/ledger";
import { isForeignCurrency } from "./currencies";
import { formatMoney } from "./money";

export interface AccountOption {
    value: number;
    label: string;
}

// Баланс виден прямо в списке: перед переводом его не нужно искать на странице счетов
export function describeAccountWithBalance(account: Account): string {
    const balanceText = formatMoney(account.balance, account.currency);

    return `${account.name}, ${balanceText}`;
}

// Валюта счёта видна прямо в списке: сумма операции и правила записывается в ней. Архивный счёт предлагается только
// как уже выбранный, и пометка объясняет, почему другие архивные счета в списке не видны
export function describeAccountChoice(account: Account): string {
    const notes = isForeignCurrency(account.currency) ? [account.currency] : [];

    if (account.isArchived) {
        notes.push("в архиве");
    }

    if (notes.length === 0) {
        return account.name;
    }

    return `${account.name} (${notes.join(", ")})`;
}

// Счёт в архиве новых движений не принимает, а счёт из соседнего поля второй раз не предлагается
export function listActiveAccountOptions(accounts: Account[], excludedAccountId: number | null = null): AccountOption[] {
    const suitableAccounts = accounts.filter((account) => !account.isArchived && account.id !== excludedAccountId);

    return suitableAccounts.map((account) => ({ value: account.id, label: describeAccountWithBalance(account) }));
}
