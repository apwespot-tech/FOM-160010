import { VueQueryPlugin } from "@tanstack/vue-query";
import type { QueryClient } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref } from "vue";

import { useBudgetsPrefetch, useBudgetsQuery } from "./useBudgets";
import * as budgetsApi from "../services/budgetsApi";
import { createQueryClient } from "../services/queryClient";
import { queryKeys } from "../services/queryKeys";
import type { BudgetMonth } from "../types/planning";

vi.mock("../services/budgetsApi");

const BUDGET_MONTH: BudgetMonth = { month: "2026-11", items: [] };
// Неиспользуемые данные TanStack Query по умолчанию удаляет через 5 минут
const SIX_MINUTES_MS = 6 * 60 * 1000;

function mountPrefetchProbe(queryClient: QueryClient): (month: string) => Promise<void> {
    const probe: { prefetchMonth?: (month: string) => Promise<void> } = {};

    const PrefetchProbe = defineComponent(() => {
        probe.prefetchMonth = useBudgetsPrefetch();

        return () => h("div");
    });

    mount(PrefetchProbe, { global: { plugins: [[VueQueryPlugin, { queryClient }]] } });

    if (probe.prefetchMonth === undefined) {
        throw new Error("Предзагрузка не создана");
    }

    return probe.prefetchMonth;
}

afterEach(() => {
    vi.clearAllMocks();
    vi.useRealTimers();
});

describe("useBudgetsPrefetch", () => {
    it("fills the same cache entry that the budgets page reads, so the page does not ask again", async () => {
        vi.mocked(budgetsApi.fetchBudgets).mockResolvedValue(BUDGET_MONTH);
        // Клиент приложения: свежие 30 секунд данные страница берёт из кэша, не спрашивая сервер снова
        const queryClient = createQueryClient();
        const prefetchMonth = mountPrefetchProbe(queryClient);

        await prefetchMonth("2026-11");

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

    it("keeps a prefetched month after the five minutes that unobserved data usually lives", async () => {
        vi.useFakeTimers();
        vi.mocked(budgetsApi.fetchBudgets).mockResolvedValue(BUDGET_MONTH);
        const queryClient = createQueryClient();
        const prefetchMonth = mountPrefetchProbe(queryClient);

        await prefetchMonth("2026-11");
        vi.advanceTimersByTime(SIX_MINUTES_MS);

        expect(queryClient.getQueryData([...queryKeys.budgets, "2026-11"])).toEqual(BUDGET_MONTH);
    });
});
