import { describe, expect, it } from "vitest";

import { accountDependentKeys, categoryDependentKeys, ledgerDependentKeys, queryKeys } from "./queryKeys";

describe("dependent query keys", () => {
    it("refreshes everything counted from operations after a ledger change", () => {
        const expectedKeys = [queryKeys.operations, queryKeys.accounts, queryKeys.budgets, queryKeys.goals, queryKeys.summary];

        expect(ledgerDependentKeys).toEqual(expectedKeys);
    });

    it("refreshes rules after an account change because archiving turns them off", () => {
        expect(accountDependentKeys).toContainEqual(queryKeys.rules);
        expect(accountDependentKeys).toContainEqual(queryKeys.goals);
    });

    it("refreshes budgets after a category change because deleting a category removes them", () => {
        expect(categoryDependentKeys).toContainEqual(queryKeys.budgets);
        expect(categoryDependentKeys).not.toContainEqual(queryKeys.operations);
    });
});
