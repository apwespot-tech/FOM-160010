import type { CategoryKind } from "./ledger";

export type RuleFrequency = "monthly" | "weekly";

export interface RecurringRuleBody {
    id: number;
    name: string;
    account_id: number;
    category_id: number;
    kind: CategoryKind;
    amount: string;
    frequency: RuleFrequency;
    day: number;
    start_date: string;
    end_date: string | null;
    is_active: boolean;
    next_date: string | null;
    created_at: string;
}

export interface RecurringRuleListBody {
    items: RecurringRuleBody[];
}

export interface RecurringRule {
    id: number;
    name: string;
    accountId: number;
    categoryId: number;
    kind: CategoryKind;
    amount: string;
    frequency: RuleFrequency;
    day: number;
    startDate: string;
    endDate: string | null;
    isActive: boolean;
    nextDate: string | null;
    createdAt: string;
}

export interface RecurringRuleInput {
    name: string;
    accountId: number;
    categoryId: number;
    amount: string;
    frequency: RuleFrequency;
    day: number;
    startDate: string;
    endDate: string | null;
}

export interface RecurringRuleValues {
    name: string;
    accountId: number;
    categoryId: number;
    amount: string;
    endDate: string | null;
}

export interface RecurringRuleChanges extends Partial<RecurringRuleValues> {
    isActive?: boolean;
}
