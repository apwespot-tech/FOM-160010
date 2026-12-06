import { VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { computed, defineComponent, h } from "vue";

import { buildMonthPeriod, useSummaryPrefetch, useSummaryQuery } from "./useSummary";
import { createQueryClient } from "../services/queryClient";
import * as summaryApi from "../services/summaryApi";
import type { Summary } from "../types/planning";

vi.mock("../services/summaryApi");

const SUMMARY: Summary = {
    dateFrom: "2026-11-01",
    dateTo: "2026-11-30",
    totalBalance: "1000.00",
    incomeTotal: "0.00",
    expenseTotal: "250.00",
    expensesByCategory: [],
    exchangeDifference: "0.00",
    budgets: [],
    goals: [],
};

describe("buildMonthPeriod", () => {
    it("covers the whole month, including February of a leap year", () => {
        expect(buildMonthPeriod("2028-02")).toEqual({ dateFrom: "2028-02-01", dateTo: "2028-02-29" });
    });
});

describe("useSummaryPrefetch", () => {
    it("fills the same cache entry that the summary page reads, so the page does not ask again", async () => {
        vi.mocked(summaryApi.fetchSummary).mockResolvedValue(SUMMARY);
        // Клиент приложения: свежие 30 секунд данные страница берёт из кэша, не спрашивая сервер снова
        const queryClient = createQueryClient();
        const probe: { prefetchMonth?: (month: string) => Promise<void> } = {};

        const PrefetchProbe = defineComponent(() => {
            probe.prefetchMonth = useSummaryPrefetch();

            return () => h("div");
        });

        mount(PrefetchProbe, { global: { plugins: [[VueQueryPlugin, { queryClient }]] } });
        await probe.prefetchMonth?.("2026-11");

        const SummaryProbe = defineComponent(() => {
            const period = computed(() => buildMonthPeriod("2026-11"));
            const { data } = useSummaryQuery(period);

            return () => h("p", data.value?.expenseTotal ?? "");
        });

        const wrapper = mount(SummaryProbe, { global: { plugins: [[VueQueryPlugin, { queryClient }]] } });
        await flushPromises();

        expect(wrapper.text()).toBe("250.00");
        expect(summaryApi.fetchSummary).toHaveBeenCalledTimes(1);
        expect(summaryApi.fetchSummary).toHaveBeenCalledWith({ dateFrom: "2026-11-01", dateTo: "2026-11-30" });
    });
});
