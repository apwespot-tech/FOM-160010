import { VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref } from "vue";

import { useBudgetsPrefetch, useBudgetsQuery } from "./useBudgets";
import * as budgetsApi from "../services/budgetsApi";
import { createQueryClient } from "../services/queryClient";
import type { BudgetMonth } from "../types/planning";

vi.mock("../services/budgetsApi");

const BUDGET_MONTH: BudgetMonth = { month: "2026-11", items: [] };

describe("useBudgetsPrefetch", () => {
    it("fills the same cache entry that the budgets page reads, so the page does not ask again", async () => {
        vi.mocked(budgetsApi.fetchBudgets).mockResolvedValue(BUDGET_MONTH);
        // Клиент приложения: свежие 30 секунд данные страница берёт из кэша, не спрашивая сервер снова
        const queryClient = createQueryClient();
        const probe: { prefetchMonth?: (month: string) => Promise<void> } = {};

        const PrefetchProbe = defineComponent(() => {
            probe.prefetchMonth = useBudgetsPrefetch();

            return () => h("div");
        });

        mount(PrefetchProbe, { global: { plugins: [[VueQueryPlugin, { queryClient }]] } });
        await probe.prefetchMonth?.("2026-11");

        const BudgetsProbe = defineComponent(() => {
            const { data } = useBudgetsQuery(ref("2026-11"));

            return () => h("p", data.value?.month ?? "");
        });

        const wrapper = mount(BudgetsProbe, { global: { plugins: [[VueQueryPlugin, { queryClient }]] } });
        await flushPromises();

        expect(wrapper.text()).toBe("2026-11");
        expect(budgetsApi.fetchBudgets).toHaveBeenCalledTimes(1);
        expect(budgetsApi.fetchBudgets).toHaveBeenCalledWith("2026-11");
    });
});
