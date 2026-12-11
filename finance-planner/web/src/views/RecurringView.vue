<script setup lang="ts">
import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Message from "primevue/message";
import ToggleSwitch from "primevue/toggleswitch";
import { useConfirm } from "primevue/useconfirm";
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";

import InfoNote from "../components/InfoNote.vue";
import LoadingStatus from "../components/LoadingStatus.vue";
import RuleDialog from "../components/RuleDialog.vue";
import TableSkeleton from "../components/skeletons/TableSkeleton.vue";
import { useAccountsQuery } from "../composables/useAccounts";
import { useBusyIds } from "../composables/useBusyIds";
import { useCategoriesQuery } from "../composables/useCategories";
import { STEADY_INDICATOR_OPTIONS, useDelayedFlag } from "../composables/useDelayedFlag";
import { useNotifier } from "../composables/useNotifier";
import { usePageHeadingFocus } from "../composables/usePageHeadingFocus";
import { useRuleMutations, useRulesQuery } from "../composables/useRules";
import { describeError } from "../services/apiClient";
import { useSessionStore } from "../stores/session";
import type { RecurringRule } from "../types/recurring";
import type { TableSkeletonColumn } from "../types/skeletons";
import { formatOperationAmount } from "../utils/ledgerLabels";
import { describeSchedule } from "../utils/ruleLabels";

const FALLBACK_TIME_ZONE = "UTC";
const DEFAULT_CURRENCY = "RUB";
const MISSING_NAME = "нет данных";
const CANCEL_BUTTON = { label: "Отмена", severity: "secondary", outlined: true };
const STALE_DATA_TEXT = "Список не обновился, на экране прежние данные";
const ACCOUNTS_ROUTE = { name: "accounts" };
// Планировщик проверяет правила раз в час, поэтому операция за новый день приходит не ровно в полночь
const SCHEDULER_NOTE = "Операции по правилам появляются в течение часа после полуночи";
const ADD_HINT_ID = "rules-add-hint";
const PAGE_HEADING_REF = "pageHeading";
// Правил у человека обычно несколько: зарплата, аренда, подписки
const TABLE_SKELETON_ROW_COUNT = 3;
// Колонки заглушки повторяют таблицу правил: на узком экране сумма, расписание и дата идут строками под названием
const TABLE_SKELETON_COLUMNS: TableSkeletonColumn[] = [
    { header: "Правило", lineWidths: ["7rem", "8rem"], narrowLineWidths: ["5rem", "8rem", "7rem"], narrowMainLineCount: 1 },
    { header: "Расписание", lineWidths: ["8rem"], isWideOnly: true },
    { header: "Сумма", lineWidths: ["6rem"], isNumeric: true, isWideOnly: true },
    { header: "Следующая дата", lineWidths: ["5.5rem"], isWideOnly: true },
    { header: "Включено", lineWidths: [], hasSwitch: true, isTitleHiddenOnNarrow: true },
    { header: "", lineWidths: [], buttonCount: 2 },
];

const session = useSessionStore();
const confirm = useConfirm();
const { notifyError, notifySuccess } = useNotifier();
const accountsQuery = useAccountsQuery();
const categoriesQuery = useCategoriesQuery();
const { data: rulesData, error, isError, isPending, refetch } = useRulesQuery();
const { deleteMutation, updateMutation } = useRuleMutations();
const { busyIds: busyRuleIds, markBusy, releaseBusy } = useBusyIds();
const { focusHeading } = usePageHeadingFocus(PAGE_HEADING_REF);

const isDialogOpen = ref(false);
const editedRule = ref<RecurringRule | null>(null);

// Переключатель PrimeVue запоминает положение сам и не возвращается, пока значение снаружи не изменилось. Поэтому до ответа
// сервера он показывает запрошенное положение, а после ошибки значение меняется обратно, и переключатель встаёт на место
const requestedStates = ref<ReadonlyMap<number, boolean>>(new Map());

const rules = computed(() => rulesData.value ?? []);
const accounts = computed(() => accountsQuery.data.value?.items ?? []);
const categories = computed(() => categoriesQuery.data.value ?? []);
const accountsById = computed(() => new Map(accounts.value.map((account) => [account.id, account])));
const categoriesById = computed(() => new Map(categories.value.map((category) => [category.id, category])));
const timeZone = computed(() => session.currentUser?.timeZone ?? FALLBACK_TIME_ZONE);
const hasAccounts = computed(() => accounts.value.length > 0);
const hasActiveAccounts = computed(() => accounts.value.some((account) => !account.isArchived));
const hasRules = computed(() => rules.value.length > 0);

const isLoading = computed(() => isPending.value || accountsQuery.isPending.value || categoriesQuery.isPending.value);
const isLoadingVisible = useDelayedFlag(isLoading, STEADY_INDICATOR_OPTIONS);
const isSkeletonShown = computed(() => isLoading.value || isLoadingVisible.value);
const skeletonClasses = computed(() => ({ "skeleton-waiting": !isLoadingVisible.value }));

// Сорвавшееся фоновое обновление не прячет уже загруженный список: он остаётся на экране с пометкой
const hasData = computed(() => rulesData.value !== undefined && accountsQuery.data.value !== undefined && categoriesQuery.data.value !== undefined);
const hasError = computed(() => isError.value || accountsQuery.isError.value || categoriesQuery.isError.value);
const hasLoadError = computed(() => hasError.value && !hasData.value);
const hasRefreshError = computed(() => hasError.value && hasData.value);
const loadErrorText = computed(() => describeError(error.value ?? accountsQuery.error.value ?? categoriesQuery.error.value));
const refreshErrorText = computed(() => `${STALE_DATA_TEXT}. ${loadErrorText.value}`);
// Недоступная кнопка объясняет себя: правило пишет операции только на действующий счёт
const isAddHintVisible = computed(() => !isLoading.value && !hasLoadError.value && hasAccounts.value && !hasActiveAccounts.value);
const addHintId = computed(() => (isAddHintVisible.value ? ADD_HINT_ID : undefined));

function isAccountArchived(rule: RecurringRule): boolean {
    return accountsById.value.get(rule.accountId)?.isArchived === true;
}

function readAccountName(rule: RecurringRule): string {
    const accountName = accountsById.value.get(rule.accountId)?.name ?? MISSING_NAME;

    return isAccountArchived(rule) ? `${accountName} (в архиве)` : accountName;
}

// Правило на архивном счёте включить нельзя, сервер ответил бы отказом: переключатель недоступен, а причина названа в строке
function isToggleLocked(rule: RecurringRule): boolean {
    return !rule.isActive && isAccountArchived(rule);
}

function buildStateId(rule: RecurringRule): string {
    return `rule-state-${rule.id}`;
}

// Недоступный переключатель ссылается на текст состояния строки, чтобы диктор назвал и причину
function readTogglePassThrough(rule: RecurringRule): Record<string, Record<string, string | undefined>> {
    const describedBy = isToggleLocked(rule) ? buildStateId(rule) : undefined;

    return { input: { "aria-describedby": describedBy } };
}

function readCategoryName(rule: RecurringRule): string {
    return categoriesById.value.get(rule.categoryId)?.name ?? MISSING_NAME;
}

function readAmountText(rule: RecurringRule): string {
    const currencyCode = accountsById.value.get(rule.accountId)?.currency ?? DEFAULT_CURRENCY;

    return formatOperationAmount(rule.kind, rule.amount, currencyCode);
}

function readAmountClass(rule: RecurringRule): Record<string, boolean> {
    return { "rules-table__amount--income": rule.kind === "income" };
}

function readScheduleText(rule: RecurringRule): string {
    const schedule = describeSchedule(rule.frequency, rule.day);

    return rule.endDate === null ? schedule : `${schedule}, до ${rule.endDate}`;
}

// Следующей даты нет у выключенного правила и у правила, срок которого вышел: состояние названо словами, а не цветом
function readNextDateText(rule: RecurringRule): string {
    if (rule.nextDate !== null) {
        return rule.nextDate;
    }

    if (rule.isActive) {
        return "Срок вышел";
    }

    return isToggleLocked(rule) ? "Выключено, счёт в архиве" : "Выключено";
}

// На узком экране дата идёт строкой под названием, поэтому к ней добавляется подпись колонки
function readNextDateDetail(rule: RecurringRule): string {
    if (rule.nextDate !== null) {
        return `Следующая дата ${rule.nextDate}`;
    }

    return readNextDateText(rule);
}

function readToggleValue(rule: RecurringRule): boolean {
    return requestedStates.value.get(rule.id) ?? rule.isActive;
}

function rememberRequestedState(ruleId: number, isActive: boolean): void {
    const nextStates = new Map(requestedStates.value);

    nextStates.set(ruleId, isActive);
    requestedStates.value = nextStates;
}

function forgetRequestedState(ruleId: number): void {
    const nextStates = new Map(requestedStates.value);

    nextStates.delete(ruleId);
    requestedStates.value = nextStates;
}

function readToggleLabel(rule: RecurringRule): string {
    return `Начислять по правилу «${rule.name}»`;
}

function readEditLabel(rule: RecurringRule): string {
    return `Изменить правило «${rule.name}»`;
}

function readRemovalLabel(rule: RecurringRule): string {
    return `Удалить правило «${rule.name}»`;
}

function openCreateDialog(): void {
    editedRule.value = null;
    isDialogOpen.value = true;
}

function openEditDialog(rule: RecurringRule): void {
    editedRule.value = rule;
    isDialogOpen.value = true;
}

function retryLoading(): void {
    void refetch();
    void accountsQuery.refetch();
    void categoriesQuery.refetch();
}

async function toggleRule(rule: RecurringRule, isActive: boolean): Promise<void> {
    markBusy(rule.id);
    rememberRequestedState(rule.id, isActive);

    try {
        await updateMutation.mutateAsync({ ruleId: rule.id, changes: { isActive } });
        notifySuccess(isActive ? "Правило включено" : "Правило выключено");
    } catch (toggleError) {
        notifyError(toggleError);
    } finally {
        forgetRequestedState(rule.id);
        releaseBusy(rule.id);
    }
}

async function removeRule(rule: RecurringRule): Promise<void> {
    markBusy(rule.id);

    try {
        await deleteMutation.mutateAsync(rule.id);
        notifySuccess("Правило удалено");
        focusHeading();
    } catch (removalError) {
        notifyError(removalError);
    } finally {
        releaseBusy(rule.id);
    }
}

function confirmRemoval(rule: RecurringRule): void {
    confirm.require({
        header: "Удалить правило?",
        message: `Правило «${rule.name}» будет удалено. Операции, которые оно уже создало, останутся в истории`,
        acceptProps: { label: "Удалить правило", severity: "danger" },
        rejectProps: CANCEL_BUTTON,
        defaultFocus: "reject",
        accept: () => void removeRule(rule),
    });
}
</script>

<template>
    <div class="rules-page">
        <header class="page-heading">
            <h1 ref="pageHeading" class="page-heading__title" tabindex="-1">Регулярные операции</h1>
            <Button label="Добавить правило" :disabled="isLoading || !hasActiveAccounts" :aria-describedby="addHintId" @click="openCreateDialog" />
            <InfoNote v-if="isAddHintVisible" :id="ADD_HINT_ID" class="page-heading__hint">
                Все счета в архиве. Чтобы добавить правило, верните счёт на странице «Счета»
            </InfoNote>
            <InfoNote v-if="hasRules" class="page-heading__hint">{{ SCHEDULER_NOTE }}</InfoNote>
        </header>

        <LoadingStatus :is-active="isLoadingVisible" text="Загрузка правил…" />

        <TableSkeleton
            v-if="isSkeletonShown"
            :class="skeletonClasses"
            :columns="TABLE_SKELETON_COLUMNS"
            :row-count="TABLE_SKELETON_ROW_COUNT"
            is-compact
            aria-hidden="true"
        />

        <div v-else-if="hasLoadError" class="state-card">
            <Message severity="error" :closable="false">{{ loadErrorText }}</Message>
            <Button label="Повторить" severity="secondary" outlined @click="retryLoading" />
        </div>

        <div v-else-if="!hasAccounts" class="state-card">
            <p class="state-card__title">Сначала добавьте счёт</p>
            <p class="state-card__text">Правило записывает операции на счёт, а счетов пока нет</p>
            <RouterLink :to="ACCOUNTS_ROUTE">Перейти к счетам</RouterLink>
        </div>

        <template v-else>
            <Message v-if="hasRefreshError" severity="warn" :closable="false">
                <div class="inline-notice">
                    <span>{{ refreshErrorText }}</span>
                    <Button label="Повторить" size="small" severity="secondary" outlined @click="retryLoading" />
                </div>
            </Message>

            <div v-if="!hasRules" class="state-card">
                <p class="state-card__title">Правил пока нет</p>
                <p class="state-card__text">Заведите зарплату, аренду или подписку, и операции будут появляться сами в назначенный день</p>
                <Button label="Добавить правило" :disabled="!hasActiveAccounts" :aria-describedby="addHintId" @click="openCreateDialog" />
            </div>

            <DataTable v-else class="rules-table" :value="rules" data-key="id">
                <Column header="Правило">
                    <template #body="{ data }">
                        <div class="rules-table__rule">
                            <span class="rules-table__name" :title="data.name">{{ data.name }}</span>
                            <span class="rules-table__details">{{ readCategoryName(data) }}, {{ readAccountName(data) }}</span>
                            <span class="rules-table__narrow rules-table__amount money" :class="readAmountClass(data)">
                                {{ readAmountText(data) }}
                            </span>
                            <span class="rules-table__details rules-table__narrow">{{ readScheduleText(data) }}</span>
                            <span class="rules-table__details rules-table__narrow">{{ readNextDateDetail(data) }}</span>
                        </div>
                    </template>
                </Column>

                <Column header="Расписание" header-class="rules-table__wide" body-class="rules-table__wide">
                    <template #body="{ data }">{{ readScheduleText(data) }}</template>
                </Column>

                <Column
                    header="Сумма"
                    header-class="rules-table__amount-header rules-table__wide"
                    body-class="rules-table__amount-cell rules-table__wide"
                >
                    <template #body="{ data }">
                        <span class="rules-table__amount money" :class="readAmountClass(data)">{{ readAmountText(data) }}</span>
                    </template>
                </Column>

                <Column header="Следующая дата" header-class="rules-table__date rules-table__wide" body-class="rules-table__wide">
                    <template #body="{ data }">
                        <span :id="buildStateId(data)" class="money">{{ readNextDateText(data) }}</span>
                    </template>
                </Column>

                <Column header="Включено" header-class="rules-table__switch-header">
                    <template #body="{ data }">
                        <ToggleSwitch
                            :model-value="readToggleValue(data)"
                            :aria-label="readToggleLabel(data)"
                            :pt="readTogglePassThrough(data)"
                            :disabled="busyRuleIds.has(data.id) || isToggleLocked(data)"
                            @update:model-value="toggleRule(data, $event)"
                        />
                    </template>
                </Column>

                <Column header-class="rules-table__actions-header">
                    <template #header>
                        <span class="visually-hidden">Действия</span>
                    </template>
                    <template #body="{ data }">
                        <div class="rules-table__actions">
                            <Button
                                severity="secondary"
                                text
                                rounded
                                size="small"
                                :aria-label="readEditLabel(data)"
                                title="Изменить"
                                :disabled="busyRuleIds.has(data.id)"
                                @click="openEditDialog(data)"
                            >
                                <template #icon>
                                    <svg class="rules-table__icon" viewBox="0 0 16 16" aria-hidden="true">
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
                                :disabled="busyRuleIds.has(data.id)"
                                @click="confirmRemoval(data)"
                            >
                                <template #icon>
                                    <svg class="rules-table__icon" viewBox="0 0 16 16" aria-hidden="true">
                                        <path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.75 8.5h5.5l.75-8.5" />
                                    </svg>
                                </template>
                            </Button>
                        </div>
                    </template>
                </Column>
            </DataTable>
        </template>

        <RuleDialog v-model:visible="isDialogOpen" :rule="editedRule" :accounts="accounts" :categories="categories" :time-zone="timeZone" />
    </div>
</template>

<style scoped>
.rules-page {
    display: grid;
    gap: 1.5rem;
}

.rules-page .page-heading {
    margin-bottom: 0;
}

/* Без min-width: 0 таблица растянула бы сетку страницы шире экрана, а широкие строки прокручиваются внутри таблицы */
.rules-table {
    min-width: 0;
}

.rules-table :deep(.p-datatable-table-container) {
    overflow-x: auto;
}

.rules-table :deep(td) {
    vertical-align: middle;
}

/* Поля ячеек поуже, чем по умолчанию в PrimeVue: шесть колонок помещаются на планшете без прокрутки вбок */
.rules-table :deep(.p-datatable-tbody > tr > td),
.rules-table :deep(.p-datatable-thead > tr > th) {
    padding-inline: 0.625rem;
}

.rules-table__rule {
    display: grid;
    gap: 0.125rem;
    min-width: 0;
}

.rules-table__name {
    max-width: 16rem;
    overflow: hidden;
    font-weight: 600;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.rules-table__details {
    color: var(--color-text-secondary);
    font-size: 0.8125rem;
}

.rules-table__narrow {
    display: none;
}

.rules-table :deep(.rules-table__amount-header) .p-datatable-column-header-content {
    justify-content: flex-end;
}

.rules-table :deep(.rules-table__amount-cell) {
    text-align: right;
}

.rules-table__amount {
    font-weight: 600;
}

.rules-table__amount--income {
    color: var(--color-success);
}

/* Заголовок переносится на две строки, а сами даты нет: так таблица помещается на планшете без прокрутки вбок */
.rules-table :deep(.rules-table__date) {
    min-width: 7rem;
}

.rules-table :deep(.rules-table__actions-header) {
    width: 4.5rem;
}

.rules-table__actions {
    display: flex;
    gap: 0.25rem;
}

.rules-table__icon {
    width: 1rem;
    height: 1rem;
    flex-shrink: 0;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}

/* Широкой раскладке правил нужно около 660 px, поэтому граница та же, что у таблицы операций: до 56rem расписание,
   сумма и дата идут строками под названием */
@media (max-width: 56rem) {
    .rules-table :deep(.rules-table__wide) {
        display: none;
    }

    .rules-table__narrow {
        display: block;
    }
}

@media (max-width: 40rem) {
    /* Подпись колонки шире самого переключателя: на узком экране она остаётся только для экранного диктора */
    .rules-table :deep(.rules-table__switch-header) .p-datatable-column-title {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
    }

    .rules-table :deep(.p-datatable-tbody > tr > td),
    .rules-table :deep(.p-datatable-thead > tr > th) {
        padding: 0.625rem 0.25rem;
    }

    .rules-table__name {
        max-width: 11rem;
    }

    .rules-table__actions {
        gap: 0;
    }

    /* На телефоне кнопки строк 2.75rem, как в таблице операций: в крупную цель пальцем попасть легче */
    .rules-table__actions :deep(.p-button.p-button-icon-only) {
        width: 2.75rem;
        height: 2.75rem;
    }

    .rules-table :deep(.rules-table__actions-header) {
        width: auto;
    }
}
</style>
