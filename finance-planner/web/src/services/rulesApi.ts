import type { RecurringRule, RecurringRuleBody, RecurringRuleChanges, RecurringRuleInput, RecurringRuleListBody } from "../types/recurring";
import { requestJson } from "./apiClient";

const RULES_ENDPOINT = "/api/recurring-rules";

function buildRuleUrl(ruleId: number): string {
    return `${RULES_ENDPOINT}/${ruleId}`;
}

function toRule(body: RecurringRuleBody): RecurringRule {
    return {
        id: body.id,
        name: body.name,
        accountId: body.account_id,
        categoryId: body.category_id,
        kind: body.kind,
        amount: body.amount,
        frequency: body.frequency,
        day: body.day,
        startDate: body.start_date,
        endDate: body.end_date,
        isActive: body.is_active,
        nextDate: body.next_date,
        createdAt: body.created_at,
    };
}

export async function fetchRules(): Promise<RecurringRule[]> {
    const body = await requestJson<RecurringRuleListBody>(RULES_ENDPOINT);

    return body.items.map(toRule);
}

export async function createRule(input: RecurringRuleInput): Promise<RecurringRule> {
    const body = await requestJson<RecurringRuleBody>(RULES_ENDPOINT, {
        method: "POST",
        body: {
            name: input.name,
            account_id: input.accountId,
            category_id: input.categoryId,
            amount: input.amount,
            frequency: input.frequency,
            day: input.day,
            start_date: input.startDate,
            end_date: input.endDate,
        },
    });

    return toRule(body);
}

export async function updateRule(ruleId: number, changes: RecurringRuleChanges): Promise<RecurringRule> {
    // В теле PATCH только изменённые поля. Конец срока может прийти и как null: так правило становится бессрочным
    const requestBody: Record<string, string | number | boolean | null> = {};

    if (changes.name !== undefined) {
        requestBody.name = changes.name;
    }

    if (changes.accountId !== undefined) {
        requestBody.account_id = changes.accountId;
    }

    if (changes.categoryId !== undefined) {
        requestBody.category_id = changes.categoryId;
    }

    if (changes.amount !== undefined) {
        requestBody.amount = changes.amount;
    }

    if (changes.endDate !== undefined) {
        requestBody.end_date = changes.endDate;
    }

    if (changes.isActive !== undefined) {
        requestBody.is_active = changes.isActive;
    }

    const body = await requestJson<RecurringRuleBody>(buildRuleUrl(ruleId), { method: "PATCH", body: requestBody });

    return toRule(body);
}

export async function deleteRule(ruleId: number): Promise<void> {
    await requestJson<undefined>(buildRuleUrl(ruleId), { method: "DELETE" });
}
