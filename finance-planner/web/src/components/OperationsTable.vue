<script setup lang="ts">
import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import type { DataTablePageEvent, DataTableSortEvent } from "primevue/datatable";
import { computed, useTemplateRef } from "vue";
import type { ComponentPublicInstance } from "vue";

import type { Account, Category, Operation, OperationKind, OperationSort } from "../types/ledger";
import { RUBLE_CURRENCY } from "../utils/currencies";
import { formatOperationAmount, isDecreasingKind, OPERATION_KIND_LABELS } from "../utils/ledgerLabels";
import { describeCurrency, groupThousands, NON_BREAKING_SPACE } from "../utils/money";
import { hasKeyboardFocusWithin, scrollToStartIfHidden } from "../utils/scrolling";

const DATE_FIELD = "date";
const ASCENDING_ORDER = 1;
const DESCENDING_ORDER = -1;
const ROWS_PER_PAGE_OPTIONS = [20, 50, 100];
const MISSING_NAME = "нет данных";

const TRANSFER_DIRECTIONS: Partial<Record<OperationKind, string>> = {
    transfer_out: "списание",
    transfer_in: "зачисление",
};

const props = defineProps<{
    operations: Operation[];
    totalCount: number;
    firstRowIndex: number;
    rowsPerPage: number;
    sort: OperationSort;
    isLoading: boolean;
    isRefreshing: boolean;
    accounts: Account[];
    categories: Category[];
    busyOperationIds: ReadonlySet<number>;
    busyTransferIds: ReadonlySet<number>;
}>();

const emit = defineEmits<{
    page: [page: number, rowsPerPage: number];
    sort: [sort: OperationSort];
    edit: [operation: Operation];
    remove: [operation: Operation];
    removeTransfer: [operation: Operation];
}>();

const table = useTemplateRef<ComponentPublicInstance>("table");

const accountsById = computed(() => new Map(props.accounts.map((account) => [account.id, account])));
const categoriesById = computed(() => new Map(props.categories.map((category) => [category.id, category])));
const sortOrder = computed(() => (props.sort === "date" ? ASCENDING_ORDER : DESCENDING_ORDER));

function readAccountName(operation: Operation): string {
    return accountsById.value.get(operation.accountId)?.name ?? MISSING_NAME;
}

function readCategoryName(operation: Operation): string {
    if (operation.categoryId === null) {
        return OPERATION_KIND_LABELS[operation.kind];
    }

    return categoriesById.value.get(operation.categoryId)?.name ?? MISSING_NAME;
}

function readAccountCurrency(operation: Operation): string {
    return accountsById.value.get(operation.accountId)?.currency ?? RUBLE_CURRENCY;
}

function readAmountText(operation: Operation): string {
    const currencyCode = readAccountCurrency(operation);

    return formatOperationAmount(operation.kind, operation.amount, currencyCode);
}

function readRubAmountText(operation: Operation): string {
    return formatOperationAmount(operation.kind, operation.amountRub, RUBLE_CURRENCY);
}

// Курс зафиксирован в самой операции: строка под рублёвой суммой показывает, по какому курсу посчитаны рубли.
// Она видна на любой ширине, а не только в подсказке: с клавиатуры и на планшете подсказку не открыть
function describeRateValue(operation: Operation): string {
    const rate = operation.exchangeRate;

    if (rate === null) {
        return "";
    }

    const currencyCode = readAccountCurrency(operation);
    const nominalText = groupThousands(String(rate.nominal));
    const rubleSign = describeCurrency(RUBLE_CURRENCY);

    return `${rate.value}${NON_BREAKING_SPACE}${rubleSign} за ${nominalText}${NON_BREAKING_SPACE}${currencyCode}`;
}

function readAmountClass(operation: Operation): string {
    if (isDecreasingKind(operation.kind)) {
        return "operations-table__amount";
    }

    return "operations-table__amount operations-table__amount--income";
}

function isTransferPart(operation: Operation): boolean {
    return operation.transferId !== null;
}

function isRuleOperation(operation: Operation): boolean {
    return operation.recurringRuleId !== null;
}

// Пока строка удаляется, её кнопки недоступны: повторное нажатие отправило бы второй DELETE.
// Обе части перевода блокируются вместе, ведь удаляется весь перевод
function isBusy(operation: Operation): boolean {
    const isTransferBusy = operation.transferId !== null && props.busyTransferIds.has(operation.transferId);

    return props.busyOperationIds.has(operation.id) || isTransferBusy;
}

function describeOperation(operation: Operation): string {
    return `${readCategoryName(operation)} от ${operation.date} на ${readAmountText(operation)}`;
}

function readEditLabel(operation: Operation): string {
    return `Изменить операцию: ${describeOperation(operation)}`;
}

function readRemovalLabel(operation: Operation): string {
    return `Удалить операцию: ${describeOperation(operation)}`;
}

// Слово «Перевод» уже есть в начале подписи, поэтому из категории части перевода берётся только направление,
// а счёт отличает два одинаковых перевода за день
function readTransferRemovalLabel(operation: Operation): string {
    const direction = TRANSFER_DIRECTIONS[operation.kind] ?? "";

    return `Удалить перевод целиком: ${direction} от ${operation.date} на ${readAmountText(operation)}, счёт ${readAccountName(operation)}`;
}

// Переключатель страниц стоит под таблицей: без прокрутки после «Следующая страница» на экране остался бы конец новой
// страницы. С клавиатуры окно остаётся на месте: прокрутка увела бы кнопку с фокусом за край окна, а следующий Tab
// вернул бы окно вниз
function changePage(event: DataTablePageEvent): void {
    emit("page", event.page + 1, event.rows);

    const tableElement: unknown = table.value?.$el;

    if (tableElement instanceof HTMLElement && !hasKeyboardFocusWithin(tableElement)) {
        scrollToStartIfHidden(tableElement);
    }
}

function changeSort(event: DataTableSortEvent): void {
    emit("sort", event.sortOrder === ASCENDING_ORDER ? "date" : "-date");
}

function requestEdit(operation: Operation): void {
    emit("edit", operation);
}

function requestRemoval(operation: Operation): void {
    emit("remove", operation);
}

function requestTransferRemoval(operation: Operation): void {
    emit("removeTransfer", operation);
}
</script>

<template>
    <DataTable
        ref="table"
        class="operations-table"
        :value="operations"
        data-key="id"
        lazy
        paginator
        :rows="rowsPerPage"
        :rows-per-page-options="ROWS_PER_PAGE_OPTIONS"
        :first="firstRowIndex"
        :total-records="totalCount"
        :loading="isLoading"
        :aria-busy="isRefreshing"
        :sort-field="DATE_FIELD"
        :sort-order="sortOrder"
        :always-show-paginator="false"
        :removable-sort="false"
        @page="changePage"
        @sort="changeSort"
    >
        <Column
            :field="DATE_FIELD"
            header="Дата"
            sortable
            header-class="operations-table__date operations-table__wide"
            body-class="operations-table__date operations-table__wide money"
        />

        <Column header="Категория">
            <template #body="{ data }">
                <div class="operations-table__category">
                    <span class="operations-table__category-name">
                        <svg v-if="isTransferPart(data)" class="operations-table__transfer-icon" viewBox="0 0 16 16" aria-hidden="true">
                            <path d="M2.5 5.5h10M10 3l2.5 2.5L10 8M13.5 10.5h-10M6 8l-2.5 2.5L6 13" />
                        </svg>
                        <span>{{ readCategoryName(data) }}</span>
                        <span v-if="isRuleOperation(data)" class="operations-table__rule-mark" title="Создана правилом регулярной операции">
                            <svg class="operations-table__rule-icon" viewBox="0 0 16 16" aria-hidden="true">
                                <path d="M13 6A5.25 5.25 0 0 0 3.4 4.4M3 2v3h3M3 10a5.25 5.25 0 0 0 9.6 1.6M13 14v-3h-3" />
                            </svg>
                            <span class="visually-hidden">, по правилу регулярной операции</span>
                        </span>
                    </span>
                    <!-- Пометка правила может уйти на следующую строку: неразрывная вместе с датой, она не давала колонке
                         сузиться, и на 360 px кнопки строк уходили под прокрутку -->
                    <span class="operations-table__details">
                        <span class="money">{{ data.date }}</span><span v-if="isRuleOperation(data)" aria-hidden="true">, по правилу</span>
                    </span>
                    <span class="operations-table__details">{{ readAccountName(data) }}</span>
                    <span v-if="data.note" class="operations-table__details operations-table__note-line" :title="data.note">{{ data.note }}</span>
                </div>
            </template>
        </Column>

        <Column header="Счёт" header-class="operations-table__wide" body-class="operations-table__wide">
            <template #body="{ data }">{{ readAccountName(data) }}</template>
        </Column>

        <Column header="Заметка" header-class="operations-table__wide" body-class="operations-table__wide operations-table__note">
            <template #body="{ data }">
                <span :title="data.note">{{ data.note }}</span>
            </template>
        </Column>

        <Column header="Сумма" header-class="operations-table__amount-header" body-class="operations-table__amount-cell">
            <template #body="{ data }">
                <span :class="readAmountClass(data)">{{ readAmountText(data) }}</span>
                <span v-if="data.exchangeRate" class="operations-table__rub">
                    <span class="operations-table__rub-amount money">≈ {{ readRubAmountText(data) }}</span>
                    <span class="operations-table__rate">
                        по курсу {{ describeRateValue(data) }} на <span class="operations-table__nowrap">{{ data.exchangeRate.date }}</span>
                    </span>
                </span>
            </template>
        </Column>

        <Column header-class="operations-table__actions-header">
            <template #header>
                <span class="visually-hidden">Действия</span>
            </template>
            <template #body="{ data }">
                <div v-if="isTransferPart(data)" class="operations-table__actions">
                    <Button
                        severity="danger"
                        text
                        rounded
                        size="small"
                        :aria-label="readTransferRemovalLabel(data)"
                        title="Удалить перевод"
                        :disabled="isBusy(data)"
                        @click="requestTransferRemoval(data)"
                    >
                        <template #icon>
                            <svg class="operations-table__icon" viewBox="0 0 16 16" aria-hidden="true">
                                <path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.75 8.5h5.5l.75-8.5" />
                            </svg>
                        </template>
                    </Button>
                </div>
                <div v-else class="operations-table__actions">
                    <Button
                        severity="secondary"
                        text
                        rounded
                        size="small"
                        :aria-label="readEditLabel(data)"
                        title="Изменить"
                        :disabled="isBusy(data)"
                        @click="requestEdit(data)"
                    >
                        <template #icon>
                            <svg class="operations-table__icon" viewBox="0 0 16 16" aria-hidden="true">
                                <path d="M10.5 2.5l3 3L6 13H3v-3z" />
                            </svg>
                        </template>
                    </Button>
                    <Button
                        severity="danger"
                        text
                        rounded
                        size="small"
                        :aria-label="readRemovalLabel(data)"
                        title="Удалить"
                        :disabled="isBusy(data)"
                        @click="requestRemoval(data)"
                    >
                        <template #icon>
                            <svg class="operations-table__icon" viewBox="0 0 16 16" aria-hidden="true">
                                <path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.75 8.5h5.5l.75-8.5" />
                            </svg>
                        </template>
                    </Button>
                </div>
            </template>
        </Column>
    </DataTable>
</template>

<style scoped>
/* Без min-width: 0 таблица растянула бы сетку страницы шире экрана, а широкие строки прокручиваются внутри таблицы */
.operations-table {
    min-width: 0;
    scroll-margin-top: 1rem;
}

/* Новые строки уже пришли, а затемнение ещё держится до конца минимального времени показа и потом гаснет с анимацией
   PrimeVue: всё это время оно не мешает нажатиям */
.operations-table[aria-busy="false"] :deep(.p-datatable-mask) {
    pointer-events: none;
}

.operations-table :deep(.p-datatable-table-container) {
    overflow-x: auto;
}

.operations-table :deep(td) {
    vertical-align: middle;
}

.operations-table :deep(.operations-table__date) {
    width: 8rem;
    white-space: nowrap;
}

.operations-table__category {
    display: grid;
    gap: 0.125rem;
    min-width: 0;
}

.operations-table__category-name {
    display: inline-flex;
    align-items: center;
    gap: 0.375rem;
}

.operations-table__transfer-icon {
    width: 1rem;
    height: 1rem;
    flex-shrink: 0;
    fill: none;
    stroke: var(--color-text-secondary);
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.operations-table__rule-mark {
    display: inline-flex;
    color: var(--color-text-secondary);
}

.operations-table__rule-icon {
    width: 0.875rem;
    height: 0.875rem;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.operations-table__details {
    display: none;
    color: var(--color-text-secondary);
    font-size: 0.8125rem;
}

.operations-table :deep(.operations-table__note) {
    max-width: 16rem;
}

.operations-table :deep(.operations-table__note) span {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

/* Заметка в узкой вёрстке не задаёт ширину колонки: строка занимает ширину, которую дали категория, дата и счёт,
   и обрезается многоточием. Без contain длинная заметка растягивала колонку и выталкивала кнопки строки за край */
.operations-table__note-line {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    contain: inline-size;
}

.operations-table :deep(.operations-table__amount-header) .p-datatable-column-header-content {
    justify-content: flex-end;
}

.operations-table :deep(.operations-table__amount-cell) {
    text-align: right;
}

.operations-table__amount {
    font-feature-settings: "tnum";
    font-variant-numeric: tabular-nums;
    font-weight: 600;
    white-space: nowrap;
}

.operations-table__rub {
    display: block;
    color: var(--color-text-secondary);
    font-size: 0.8125rem;
}

.operations-table__rub-amount {
    white-space: nowrap;
}

.operations-table__rate {
    display: block;
    max-width: 14rem;
    margin-left: auto;
    font-size: 0.75rem;
}

/* Дата курса не разрывается по дефисам: в узкой колонке год иначе остался бы на одной строке, а месяц и день на другой */
.operations-table__nowrap {
    white-space: nowrap;
}

.operations-table__amount--income {
    color: var(--color-success);
}

.operations-table :deep(.operations-table__actions-header) {
    width: 5.5rem;
}

.operations-table__actions {
    display: flex;
    gap: 0.25rem;
}

.operations-table__icon {
    width: 1rem;
    height: 1rem;
    flex-shrink: 0;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}

/* Широкой раскладке с датой, счётом и заметкой нужно около 844 px: на планшете колонка суммы и кнопки уходили
   под прокрутку внутри таблицы. До 56rem дата, счёт и заметка идут строками под категорией, как на телефоне */
@media (max-width: 56rem) {
    .operations-table :deep(.operations-table__wide) {
        display: none;
    }

    .operations-table__details {
        display: block;
    }

    .operations-table :deep(.operations-table__date) {
        width: auto;
    }
}

@media (max-width: 40rem) {
    /* На ширине 320 px шестизначная сумма, подпись перевода и две кнопки занимают всю строку: поля ячеек поуже */
    .operations-table :deep(.p-datatable-tbody > tr > td),
    .operations-table :deep(.p-datatable-thead > tr > th) {
        padding: 0.625rem 0.125rem;
    }

    .operations-table__amount {
        font-size: 0.875rem;
    }

    .operations-table__actions {
        gap: 0;
    }

    /* На телефоне кнопки строк 2.75rem: в крупную цель пальцем попасть легче. Высота задана вместе с шириной, иначе
       правило PrimeVue для круглой кнопки-значка оставляло овал 28×32 px */
    .operations-table__actions :deep(.p-button.p-button-icon-only) {
        width: 2.75rem;
        height: 2.75rem;
    }

    .operations-table :deep(.operations-table__actions-header) {
        width: auto;
    }
}

/* При ширине меньше 360 px шестизначная сумма и две кнопки по 2.75rem не помещаются в строку: кнопки 2.25rem, это выше
   минимума WCAG в 24 px */
@media (max-width: 22.4375rem) {
    .operations-table__actions :deep(.p-button.p-button-icon-only) {
        width: 2.25rem;
        height: 2.25rem;
    }
}
</style>
