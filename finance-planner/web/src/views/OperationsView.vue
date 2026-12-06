<script setup lang="ts">
import Button from "primevue/button";
import Message from "primevue/message";
import { useConfirm } from "primevue/useconfirm";
import { computed, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import CategoriesDialog from "../components/CategoriesDialog.vue";
import InfoNote from "../components/InfoNote.vue";
import LoadingStatus from "../components/LoadingStatus.vue";
import OperationDialog from "../components/OperationDialog.vue";
import OperationFilters from "../components/OperationFilters.vue";
import OperationsTable from "../components/OperationsTable.vue";
import OperationFiltersSkeleton from "../components/skeletons/OperationFiltersSkeleton.vue";
import TableSkeleton from "../components/skeletons/TableSkeleton.vue";
import TransferDialog from "../components/TransferDialog.vue";
import { useAccountsQuery } from "../composables/useAccounts";
import { useBusyIds } from "../composables/useBusyIds";
import { useCategoriesQuery } from "../composables/useCategories";
import { STEADY_INDICATOR_OPTIONS, useDelayedFlag } from "../composables/useDelayedFlag";
import { useNotifier } from "../composables/useNotifier";
import { useOperationMutations, useOperationsQuery } from "../composables/useOperations";
import { usePageHeadingFocus } from "../composables/usePageHeadingFocus";
import { useTransferMutations } from "../composables/useTransfers";
import { describeError } from "../services/apiClient";
import { useSessionStore } from "../stores/session";
import type { Operation, OperationFilters as OperationFilterValues, OperationListParameters, OperationSort } from "../types/ledger";
import type { TableSkeletonColumn } from "../types/skeletons";
import { formatOperationAmount } from "../utils/ledgerLabels";
import { DEFAULT_GROUPING_DIGITS, formatMoney } from "../utils/money";
import type { MoneyFormatOptions } from "../utils/money";

const DEFAULT_PAGE_SIZE = 20;
const FIRST_PAGE = 1;
const DEFAULT_SORT: OperationSort = "-date";
const FALLBACK_TIME_ZONE = "UTC";
const DEFAULT_CURRENCY = "RUB";
const ACCOUNTS_ROUTE = { name: "accounts" };
const CANCEL_BUTTON = { label: "Отмена", severity: "secondary", outlined: true };
const STALE_DATA_TEXT = "Список не обновился, на экране прежние данные";
const TRANSFER_HINT_ID = "operations-transfer-hint";
const MIN_TRANSFER_ACCOUNT_COUNT = 2;
// В тексте подтверждения сумма пишется как в предложении: четырёхзначные числа слитно, в отличие от столбца таблицы
const SENTENCE_MONEY_FORMAT: MoneyFormatOptions = { groupingDigits: DEFAULT_GROUPING_DIGITS };
// Справку о счетах в архиве диктор читает при каждом открытии страницы, поэтому она не прерывает его, а ждёт паузы
const POLITE_NOTICE_PASS_THROUGH = { root: { role: "status", "aria-live": "polite" } };
const PAGE_HEADING_REF = "pageHeading";
// Десять строк заглушки закрывают экран компьютера, а настоящая страница списка длиннее
const TABLE_SKELETON_ROW_COUNT = 10;
// Колонки заглушки повторяют OperationsTable: на узком экране дата и счёт идут строками под категорией
const TABLE_SKELETON_COLUMNS: TableSkeletonColumn[] = [
    { header: "Дата", lineWidths: ["5.5rem"], isWideOnly: true },
    { header: "Категория", lineWidths: ["6.5rem"], narrowLineWidths: ["5rem", "6rem"] },
    { header: "Счёт", lineWidths: ["6rem"], isWideOnly: true },
    { header: "Заметка", lineWidths: ["8rem"], isWideOnly: true },
    { header: "Сумма", lineWidths: ["6rem"], isNumeric: true },
    { header: "", lineWidths: [], buttonCount: 2 },
];

function createEmptyFilters(): OperationFilterValues {
    return {
        dateFrom: null,
        dateTo: null,
        accountId: null,
        categoryId: null,
        kind: null,
    };
}

const session = useSessionStore();
const confirm = useConfirm();
const { notifyError, notifySuccess } = useNotifier();
const accountsQuery = useAccountsQuery();
const categoriesQuery = useCategoriesQuery();
const { deleteMutation } = useOperationMutations();
const { deleteMutation: deleteTransferMutation } = useTransferMutations();
const { busyIds: busyOperationIds, markBusy, releaseBusy } = useBusyIds();
const { busyIds: busyTransferIds, markBusy: markTransferBusy, releaseBusy: releaseTransferBusy } = useBusyIds();
const { focusHeading } = usePageHeadingFocus(PAGE_HEADING_REF);

const filters = ref<OperationFilterValues>(createEmptyFilters());
const page = ref(FIRST_PAGE);
const pageSize = ref(DEFAULT_PAGE_SIZE);
const sort = ref<OperationSort>(DEFAULT_SORT);
const isDialogOpen = ref(false);
const isTransferDialogOpen = ref(false);
const isCategoriesDialogOpen = ref(false);
const editedOperation = ref<Operation | null>(null);

const listParameters = computed<OperationListParameters>(() => ({
    ...filters.value,
    page: page.value,
    pageSize: pageSize.value,
    sort: sort.value,
}));

const { data, error, isError, isFetching, isPending, refetch } = useOperationsQuery(listParameters);

const accounts = computed(() => accountsQuery.data.value?.items ?? []);
const categories = computed(() => categoriesQuery.data.value ?? []);
const operations = computed(() => data.value?.items ?? []);
const totalCount = computed(() => data.value?.count ?? 0);
const firstRowIndex = computed(() => (page.value - FIRST_PAGE) * pageSize.value);
const timeZone = computed(() => session.currentUser?.timeZone ?? FALLBACK_TIME_ZONE);
const hasAccounts = computed(() => accounts.value.length > 0);
const activeAccountCount = computed(() => accounts.value.filter((account) => !account.isArchived).length);
const hasActiveAccounts = computed(() => activeAccountCount.value > 0);
const canTransfer = computed(() => activeAccountCount.value >= MIN_TRANSFER_ACCOUNT_COUNT);
// Подсказка объясняет недоступную кнопку перевода, когда действующий счёт один: без второго переводить некуда
const isTransferHintVisible = computed(() => activeAccountCount.value === 1);
const transferHintId = computed(() => (isTransferHintVisible.value ? TRANSFER_HINT_ID : undefined));
const hasActiveFilters = computed(() => Object.values(filters.value).some((value) => value !== null));
const hasOperations = computed(() => totalCount.value > 0);

// Счета и категории нужны и фильтрам, и таблице, поэтому без них страница ждёт целиком, а список операций ждёт отдельно
const isReferenceLoading = computed(() => accountsQuery.isPending.value || categoriesQuery.isPending.value);
const isReferenceLoadingVisible = useDelayedFlag(isReferenceLoading, STEADY_INDICATOR_OPTIONS);
const isOperationsLoadingVisible = useDelayedFlag(isPending, STEADY_INDICATOR_OPTIONS);
const isReferenceSkeletonShown = computed(() => isReferenceLoading.value || isReferenceLoadingVisible.value);
const isOperationsSkeletonShown = computed(() => isPending.value || isOperationsLoadingVisible.value);
// Затемнение относится к уже показанной таблице. Первую загрузку показывает заглушка, и если бы её запрос поднимал
// ещё и затемнение, таблица вышла бы из-под заглушки затемнённой и тут же посветлела бы
const isListRefreshing = computed(() => isFetching.value && data.value !== undefined);
// Затемнение таблицы ждёт 400 мс, как и другие индикаторы, и держится, пока удаляется строка
const isTableBusy = computed(() => isListRefreshing.value || deleteMutation.isPending.value || deleteTransferMutation.isPending.value);
const isTableBusyVisible = useDelayedFlag(isTableBusy, STEADY_INDICATOR_OPTIONS);
const referenceSkeletonClasses = computed(() => ({ "skeleton-waiting": !isReferenceLoadingVisible.value }));
const operationsSkeletonClasses = computed(() => ({ "skeleton-waiting": !isOperationsLoadingVisible.value }));
const isFirstLoadVisible = computed(() => isReferenceLoadingVisible.value || isOperationsLoadingVisible.value);
const isLoadingStatusActive = computed(() => isFirstLoadVisible.value || isTableBusyVisible.value);
// Первая загрузка и обновление уже показанного списка называются по-разному: во втором случае прежние строки на месте
const loadingStatusText = computed(() => (isFirstLoadVisible.value ? "Загрузка операций…" : "Обновление списка операций…"));

// Сорвавшееся фоновое обновление не прячет уже загруженные данные: они остаются на экране с пометкой
const hasReferenceData = computed(() => accountsQuery.data.value !== undefined && categoriesQuery.data.value !== undefined);
const hasReferenceError = computed(() => accountsQuery.isError.value || categoriesQuery.isError.value);
const hasReferenceLoadError = computed(() => hasReferenceError.value && !hasReferenceData.value);
const hasOperationsLoadError = computed(() => isError.value && data.value === undefined);

const hasRefreshError = computed(() => {
    const hasStaleReferences = hasReferenceError.value && hasReferenceData.value;
    const hasStaleOperations = isError.value && data.value !== undefined;

    return hasStaleReferences || hasStaleOperations;
});

const loadError = computed(() => error.value ?? accountsQuery.error.value ?? categoriesQuery.error.value);
const loadErrorText = computed(() => describeError(loadError.value));
const refreshErrorText = computed(() => `${STALE_DATA_TEXT}. ${loadErrorText.value}`);

// Новый фильтр показывает подборку с первой страницы
watch(
    filters,
    () => {
        page.value = FIRST_PAGE;
    },
    { deep: true },
);

// Если удалили последнюю строку последней страницы, показывается предыдущая
watch(data, (currentPage) => {
    const isPageBeyondEnd = currentPage !== undefined && currentPage.items.length === 0 && page.value > FIRST_PAGE;

    if (isPageBeyondEnd) {
        page.value -= 1;
    }
});

function resetFilters(): void {
    filters.value = createEmptyFilters();
}

function changePage(nextPage: number, rowsPerPage: number): void {
    page.value = nextPage;
    pageSize.value = rowsPerPage;
}

function changeSort(nextSort: OperationSort): void {
    sort.value = nextSort;
    page.value = FIRST_PAGE;
}

function openCreateDialog(): void {
    editedOperation.value = null;
    isDialogOpen.value = true;
}

function openEditDialog(operation: Operation): void {
    editedOperation.value = operation;
    isDialogOpen.value = true;
}

function openTransferDialog(): void {
    isTransferDialogOpen.value = true;
}

function openCategoriesDialog(): void {
    isCategoriesDialogOpen.value = true;
}

function retryLoading(): void {
    void refetch();
    void accountsQuery.refetch();
    void categoriesQuery.refetch();
}

async function removeOperation(operation: Operation): Promise<void> {
    markBusy(operation.id);

    try {
        await deleteMutation.mutateAsync(operation.id);
        notifySuccess("Операция удалена");
        focusHeading();
    } catch (removalError) {
        notifyError(removalError);
    } finally {
        releaseBusy(operation.id);
    }
}

function confirmRemoval(operation: Operation): void {
    const currencyCode = accounts.value.find((account) => account.id === operation.accountId)?.currency ?? DEFAULT_CURRENCY;
    const amountText = formatOperationAmount(operation.kind, operation.amount, currencyCode, SENTENCE_MONEY_FORMAT);

    confirm.require({
        header: "Удалить операцию?",
        message: `Операция от ${operation.date} на ${amountText} будет удалена без возможности восстановления`,
        acceptProps: { label: "Удалить операцию", severity: "danger" },
        rejectProps: CANCEL_BUTTON,
        defaultFocus: "reject",
        accept: () => void removeOperation(operation),
    });
}

async function removeTransfer(transferId: number): Promise<void> {
    markTransferBusy(transferId);

    try {
        await deleteTransferMutation.mutateAsync(transferId);
        notifySuccess("Перевод удалён");
        focusHeading();
    } catch (removalError) {
        notifyError(removalError);
    } finally {
        releaseTransferBusy(transferId);
    }
}

// Перевод удаляется целиком, а в подтверждении стоит сумма нажатой операции без знака. При одной валюте у списания
// и зачисления она одна, а при переводе между валютами это сумма в валюте счёта нажатой операции
function confirmTransferRemoval(operation: Operation): void {
    const transferId = operation.transferId;

    if (transferId === null) {
        return;
    }

    const currencyCode = accounts.value.find((account) => account.id === operation.accountId)?.currency ?? DEFAULT_CURRENCY;
    const amountText = formatMoney(operation.amount, currencyCode, SENTENCE_MONEY_FORMAT);

    confirm.require({
        header: "Удалить перевод?",
        message: `Перевод от ${operation.date} на ${amountText} будет удалён вместе с обеими операциями, балансы счетов вернутся к прежним`,
        acceptProps: { label: "Удалить перевод", severity: "danger" },
        rejectProps: CANCEL_BUTTON,
        defaultFocus: "reject",
        accept: () => void removeTransfer(transferId),
    });
}
</script>

<template>
    <div class="operations-page">
        <header class="page-heading">
            <h1 ref="pageHeading" class="page-heading__title" tabindex="-1">Операции</h1>
            <div class="page-heading__actions">
                <Button label="Добавить операцию" :disabled="!hasActiveAccounts" @click="openCreateDialog" />
                <Button
                    label="Перевести между счетами"
                    severity="secondary"
                    outlined
                    :disabled="!canTransfer"
                    :aria-describedby="transferHintId"
                    @click="openTransferDialog"
                />
                <Button label="Категории" severity="secondary" outlined :disabled="isReferenceLoading" @click="openCategoriesDialog" />
            </div>
            <InfoNote v-if="isTransferHintVisible" :id="TRANSFER_HINT_ID" class="page-heading__hint">
                Для перевода нужен второй действующий счёт
            </InfoNote>
        </header>

        <LoadingStatus :is-active="isLoadingStatusActive" :text="loadingStatusText" />

        <div v-if="isReferenceSkeletonShown" class="operations-page__skeleton" :class="referenceSkeletonClasses" aria-hidden="true">
            <OperationFiltersSkeleton />
            <TableSkeleton :columns="TABLE_SKELETON_COLUMNS" :row-count="TABLE_SKELETON_ROW_COUNT" />
        </div>

        <div v-else-if="hasReferenceLoadError" class="state-card">
            <Message severity="error" :closable="false">{{ loadErrorText }}</Message>
            <Button label="Повторить" severity="secondary" outlined @click="retryLoading" />
        </div>

        <div v-else-if="!hasAccounts" class="state-card">
            <p class="state-card__title">Сначала добавьте счёт</p>
            <p class="state-card__text">Доход или расход записывается на счёт, а счетов пока нет</p>
            <RouterLink :to="ACCOUNTS_ROUTE">Перейти к счетам</RouterLink>
        </div>

        <template v-else>
            <Message v-if="!hasActiveAccounts" severity="info" :closable="false" :pt="POLITE_NOTICE_PASS_THROUGH">
                <div class="inline-notice">
                    <span>Все счета в архиве. Чтобы записать операцию, верните счёт из архива</span>
                    <RouterLink :to="ACCOUNTS_ROUTE">Перейти к счетам</RouterLink>
                </div>
            </Message>

            <Message v-if="hasRefreshError" severity="warn" :closable="false">
                <div class="inline-notice">
                    <span>{{ refreshErrorText }}</span>
                    <Button label="Повторить" size="small" severity="secondary" outlined @click="retryLoading" />
                </div>
            </Message>

            <OperationFilters
                v-model:filters="filters"
                :accounts="accounts"
                :categories="categories"
                :has-active-filters="hasActiveFilters"
                @reset="resetFilters"
            />

            <TableSkeleton
                v-if="isOperationsSkeletonShown"
                :class="operationsSkeletonClasses"
                :columns="TABLE_SKELETON_COLUMNS"
                :row-count="TABLE_SKELETON_ROW_COUNT"
                aria-hidden="true"
            />

            <div v-else-if="hasOperationsLoadError" class="state-card">
                <Message severity="error" :closable="false">{{ loadErrorText }}</Message>
                <Button label="Повторить" severity="secondary" outlined @click="retryLoading" />
            </div>

            <div v-else-if="!hasOperations && !hasActiveFilters" class="state-card">
                <p class="state-card__title">Операций пока нет</p>
                <p class="state-card__text">Запишите первый доход или расход, баланс счёта пересчитается сам</p>
                <Button label="Добавить операцию" :disabled="!hasActiveAccounts" @click="openCreateDialog" />
            </div>

            <div v-else-if="!hasOperations" class="state-card">
                <p class="state-card__title">Ничего не найдено</p>
                <p class="state-card__text">По выбранным условиям операций нет</p>
                <Button label="Сбросить фильтры" severity="secondary" outlined @click="resetFilters" />
            </div>

            <OperationsTable
                v-else
                :operations="operations"
                :total-count="totalCount"
                :first-row-index="firstRowIndex"
                :rows-per-page="pageSize"
                :sort="sort"
                :is-loading="isTableBusyVisible"
                :is-refreshing="isTableBusy"
                :accounts="accounts"
                :categories="categories"
                :busy-operation-ids="busyOperationIds"
                :busy-transfer-ids="busyTransferIds"
                @page="changePage"
                @sort="changeSort"
                @edit="openEditDialog"
                @remove="confirmRemoval"
                @remove-transfer="confirmTransferRemoval"
            />
        </template>

        <OperationDialog
            v-model:visible="isDialogOpen"
            :operation="editedOperation"
            :accounts="accounts"
            :categories="categories"
            :time-zone="timeZone"
        />

        <TransferDialog v-model:visible="isTransferDialogOpen" :accounts="accounts" :time-zone="timeZone" />
        <CategoriesDialog v-model:visible="isCategoriesDialogOpen" :categories="categories" />
    </div>
</template>

<style scoped>
.operations-page {
    display: grid;
    gap: 1.5rem;
}

.operations-page .page-heading {
    margin-bottom: 0;
}

/* Заглушка повторяет страницу: панель фильтров и таблица с тем же интервалом */
.operations-page__skeleton {
    display: grid;
    gap: 1.5rem;
}
</style>
