export type AccountKind = "cash" | "card" | "savings";

export interface AccountBody {
    id: number;
    name: string;
    kind: AccountKind;
    currency: string;
    initial_balance: string;
    balance: string;
    balance_rub: string;
    rate_date: string | null;
    is_archived: boolean;
    created_at: string;
}

export interface AccountListBody {
    items: AccountBody[];
    total_balance: string;
}

export interface Account {
    id: number;
    name: string;
    kind: AccountKind;
    currency: string;
    initialBalance: string;
    balance: string;
    balanceRub: string;
    rateDate: string | null;
    isArchived: boolean;
    createdAt: string;
}

export interface AccountList {
    items: Account[];
    totalBalance: string;
}

export interface AccountCreateInput {
    name: string;
    kind: AccountKind;
    currency: string;
    initialBalance: string;
}

export interface AccountUpdateInput {
    name?: string;
    initialBalance?: string;
    isArchived?: boolean;
}

export type AccountValues = Required<AccountUpdateInput>;

export type CategoryKind = "income" | "expense";
export type OperationKind = "income" | "expense" | "transfer_out" | "transfer_in";
export type OperationSort = "-date" | "date";

export interface CategoryBody {
    id: number;
    name: string;
    kind: CategoryKind;
    is_common: boolean;
}

export interface Category {
    id: number;
    name: string;
    kind: CategoryKind;
    isCommon: boolean;
}

export interface CategoryInput {
    name: string;
    kind: CategoryKind;
}

export interface FixedRate {
    date: string;
    nominal: number;
    value: string;
}

export interface OperationBody {
    id: number;
    kind: OperationKind;
    account_id: number;
    category_id: number | null;
    amount: string;
    date: string;
    note: string;
    transfer_id: number | null;
    recurring_rule_id: number | null;
    exchange_rate: FixedRate | null;
    amount_rub: string;
    created_at: string;
}

export interface OperationPageBody {
    items: OperationBody[];
    count: number;
}

export interface Operation {
    id: number;
    kind: OperationKind;
    accountId: number;
    categoryId: number | null;
    amount: string;
    date: string;
    note: string;
    transferId: number | null;
    recurringRuleId: number | null;
    exchangeRate: FixedRate | null;
    amountRub: string;
    createdAt: string;
}

export interface OperationPage {
    items: Operation[];
    count: number;
}

export interface OperationFilters {
    dateFrom: string | null;
    dateTo: string | null;
    accountId: number | null;
    categoryId: number | null;
    kind: OperationKind | null;
}

export interface OperationListParameters extends OperationFilters {
    page: number;
    pageSize: number;
    sort: OperationSort;
}

export interface OperationInput {
    kind: CategoryKind;
    accountId: number;
    categoryId: number;
    amount: string;
    date: string;
    note: string;
}

export type OperationValues = Omit<OperationInput, "kind">;
export type OperationChanges = Partial<OperationValues>;

export interface TransferBody {
    id: number;
    from_account_id: number;
    to_account_id: number;
    amount_out: string;
    amount_in: string;
    exchange_difference: string;
    date: string;
    note: string;
    created_at: string;
}

export interface Transfer {
    id: number;
    fromAccountId: number;
    toAccountId: number;
    amountOut: string;
    amountIn: string;
    exchangeDifference: string;
    date: string;
    note: string;
    createdAt: string;
}

export interface TransferInput {
    fromAccountId: number;
    toAccountId: number;
    amountOut: string;
    // Сумма зачисления нужна только между валютами: при одной валюте зачислено столько же, сколько списано
    amountIn: string | null;
    date: string;
    note: string;
}
