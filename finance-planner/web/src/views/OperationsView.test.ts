import { flushPromises, shallowMount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref, watch } from "vue";
import type { Ref } from "vue";

import OperationsView from "./OperationsView.vue";
import { LOADING_INDICATOR_DELAY_MS } from "../composables/useDelayedFlag";
import type { Account, Operation, OperationPage } from "../types/ledger";

interface OperationsQueryState {
    data: Ref<OperationPage | undefined>;
    error: Ref<Error | null>;
    isError: Ref<boolean>;
    isFetching: Ref<boolean>;
    isPending: Ref<boolean>;
    refetch: () => Promise<void>;
}

const mockState = vi.hoisted(() => ({ operationsQuery: null as unknown }));

vi.mock("../composables/useOperations", async () => {
    const { ref: createRef } = await vi.importActual<typeof import("vue")>("vue");

    return {
        useOperationsQuery: () => mockState.operationsQuery,
        useOperationMutations: () => ({ deleteMutation: { isPending: createRef(false), mutateAsync: vi.fn() } }),
    };
});

vi.mock("../composables/useTransfers", async () => {
    const { ref: createRef } = await vi.importActual<typeof import("vue")>("vue");

    return { useTransferMutations: () => ({ deleteMutation: { isPending: createRef(false), mutateAsync: vi.fn() } }) };
});

vi.mock("../composables/useAccounts");
vi.mock("../composables/useCategories");
vi.mock("../composables/useNotifier", () => ({ useNotifier: () => ({ notifyError: vi.fn(), notifySuccess: vi.fn() }) }));
vi.mock("../stores/session", () => ({ useSessionStore: () => ({ currentUser: { timeZone: "UTC" } }) }));
vi.mock("primevue/useconfirm", () => ({ useConfirm: () => ({ require: vi.fn() }) }));

const ACCOUNT: Account = {
    id: 1,
    name: "Карта",
    kind: "card",
    currency: "RUB",
    initialBalance: "0.00",
    balance: "1000.00",
    balanceRub: "1000.00",
    rateDate: null,
    isArchived: false,
    createdAt: "2026-11-01T10:00:00Z",
};

const OPERATION: Operation = {
    id: 7,
    kind: "expense",
    accountId: 1,
    categoryId: null,
    amount: "250.00",
    date: "2026-12-01",
    note: "",
    transferId: null,
    recurringRuleId: null,
    exchangeRate: null,
    amountRub: "250.00",
    createdAt: "2026-12-01T10:00:00Z",
};

// Ответ приходит позже, чем появилась заглушка, но раньше конца её минимального показа: самое тесное окно
const RESPONSE_AFTER_SKELETON_MS = 150;
const UNTIL_INDICATORS_SETTLE_MS = 1000;

async function mockReferenceQueries(): Promise<void> {
    const accounts = await import("../composables/useAccounts");
    const categories = await import("../composables/useCategories");
    const referenceState = { isPending: ref(false), isError: ref(false), error: ref(null), refetch: vi.fn() };

    vi.mocked(accounts.useAccountsQuery).mockReturnValue({
        ...referenceState,
        data: ref({ items: [ACCOUNT], totalBalance: "1000.00" }),
    } as unknown as ReturnType<typeof accounts.useAccountsQuery>);

    vi.mocked(categories.useCategoriesQuery).mockReturnValue({
        ...referenceState,
        data: ref([]),
    } as unknown as ReturnType<typeof categories.useCategoriesQuery>);
}

function createPendingOperationsQuery(): OperationsQueryState {
    return {
        data: ref(undefined),
        error: ref(null),
        isError: ref(false),
        isFetching: ref(true),
        isPending: ref(true),
        refetch: vi.fn(),
    };
}

beforeEach(() => {
    vi.useFakeTimers();
});

afterEach(() => {
    vi.useRealTimers();
});

describe("OperationsView", () => {
    it("shows the first page without dimming it right after the skeleton", async () => {
        await mockReferenceQueries();
        const operationsQuery = createPendingOperationsQuery();
        const tableLoadingStates: boolean[] = [];

        mockState.operationsQuery = operationsQuery;

        // Таблица записывает каждое состояние затемнения, с каким она появилась и какое получала потом
        const TableProbe = defineComponent({
            props: { isLoading: { type: Boolean, required: true } },
            setup(props) {
                watch(() => props.isLoading, (isLoading) => tableLoadingStates.push(isLoading), { immediate: true });

                return () => h("div");
            },
        });

        shallowMount(OperationsView, { global: { stubs: { OperationsTable: TableProbe } } });
        await vi.advanceTimersByTimeAsync(LOADING_INDICATOR_DELAY_MS + RESPONSE_AFTER_SKELETON_MS);

        operationsQuery.data.value = { items: [OPERATION], count: 1 };
        operationsQuery.isPending.value = false;
        operationsQuery.isFetching.value = false;
        await flushPromises();
        // Асинхронное продвижение отрабатывает задачи Vue между таймерами, как браузер между кадрами
        await vi.advanceTimersByTimeAsync(UNTIL_INDICATORS_SETTLE_MS);

        expect(tableLoadingStates).toEqual([false]);
    });
});
