import type { Account } from "../types/ledger";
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

// Счёт в архиве новых движений не принимает, а счёт из соседнего поля второй раз не предлагается
export function listActiveAccountOptions(accounts: Account[], excludedAccountId: number | null = null): AccountOption[] {
    const suitableAccounts = accounts.filter((account) => !account.isArchived && account.id !== excludedAccountId);

    return suitableAccounts.map((account) => ({ value: account.id, label: describeAccountWithBalance(account) }));
}
