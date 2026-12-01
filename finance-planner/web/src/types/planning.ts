export interface BudgetBody {
    id: number;
    category_id: number;
    month: string;
    limit_amount: string;
    spent_amount: string;
    remaining_amount: string;
    is_exceeded: boolean;
}

export interface BudgetMonthBody {
    month: string;
    items: BudgetBody[];
}

export interface BudgetListBody {
    items: BudgetBody[];
}

export interface Budget {
    id: number;
    categoryId: number;
    month: string;
    limitAmount: string;
    spentAmount: string;
    remainingAmount: string;
    isExceeded: boolean;
}

export interface BudgetMonth {
    month: string;
    items: Budget[];
}

export interface BudgetInput {
    categoryId: number;
    month: string;
    limitAmount: string;
}
