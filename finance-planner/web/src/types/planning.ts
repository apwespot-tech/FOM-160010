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

export interface GoalBody {
    id: number;
    name: string;
    target_amount: string;
    deadline: string;
    account_id: number | null;
    saved_amount: string;
    current_amount: string;
    remaining_amount: string;
    progress_percent: number;
    months_left: number;
    monthly_amount: string;
    is_reached: boolean;
    is_overdue: boolean;
    created_at: string;
}

export interface GoalListBody {
    items: GoalBody[];
}

export interface Goal {
    id: number;
    name: string;
    targetAmount: string;
    deadline: string;
    accountId: number | null;
    savedAmount: string;
    currentAmount: string;
    remainingAmount: string;
    progressPercent: number;
    monthsLeft: number;
    monthlyAmount: string;
    isReached: boolean;
    isOverdue: boolean;
    createdAt: string;
}

export interface GoalValues {
    name: string;
    targetAmount: string;
    deadline: string;
    accountId: number | null;
    savedAmount: string;
}

export type GoalChanges = Partial<GoalValues>;
