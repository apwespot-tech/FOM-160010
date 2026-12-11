<script setup lang="ts">
import Button from "primevue/button";
import Message from "primevue/message";
import ProgressBar from "primevue/progressbar";
import { computed, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import ExpenseChart from "../components/ExpenseChart.vue";
import ExpenseChartEmpty from "../components/ExpenseChartEmpty.vue";
import InfoNote from "../components/InfoNote.vue";
import LoadingStatus from "../components/LoadingStatus.vue";
import MonthSwitcher from "../components/MonthSwitcher.vue";
import ExpenseChartSkeleton from "../components/skeletons/ExpenseChartSkeleton.vue";
import SkeletonText from "../components/skeletons/SkeletonText.vue";
import SummaryListSkeleton from "../components/skeletons/SummaryListSkeleton.vue";
import { useAccountsQuery } from "../composables/useAccounts";
import { useAdjacentMonthsPrefetch } from "../composables/useAdjacentMonthsPrefetch";
import { useCategoriesQuery } from "../composables/useCategories";
import { STEADY_INDICATOR_OPTIONS, useDelayedFlag } from "../composables/useDelayedFlag";
import { buildMonthPeriod, useSummaryPrefetch, useSummaryQuery } from "../composables/useSummary";
import { describeError } from "../services/apiClient";
import { useSessionStore } from "../stores/session";
import type { Budget, ExpenseSlice, Goal, SummaryPeriod } from "../types/planning";
import { describeExchangeDifference, FOREIGN_BALANCE_NOTE, isForeignCurrency } from "../utils/currencies";
import { readTodayInTimeZone } from "../utils/dates";
import { readMonthOfDate } from "../utils/months";
import { allowBreaksBetweenGroups, formatMoney, NON_BREAKING_SPACE } from "../utils/money";
import { calculatePercent, calculateShare } from "../utils/progress";

// Сводка API считает все суммы в рублях
const SUMMARY_CURRENCY = "RUB";
const FALLBACK_TIME_ZONE = "UTC";
const MISSING_NAME = "нет данных";
const FULL_PERCENT = 100;
const MONTH_TITLE_ID = "summary-month-title";
const STALE_DATA_TEXT = "Сводка не обновилась, на экране прежние данные";
const ACCOUNTS_ROUTE = { name: "accounts" };
const BUDGETS_ROUTE_NAME = "budgets";
const GOALS_ROUTE = { name: "goals" };
// Подписи известны до ответа сервера: заглушка показывает их настоящим текстом, и они переносятся так же, как на готовой странице
const BALANCE_LABEL = "Общий баланс";
const BALANCE_HINT = "На сегодня, со счетами в архиве";
const INCOME_LABEL = "Доходы за месяц";
const EXPENSE_LABEL = "Расходы за месяц";
const MONTH_FIGURE_LABELS = [INCOME_LABEL, EXPENSE_LABEL];
const TRANSFERS_NOTE = "Переводы между своими счетами в доходы и расходы не входят";
const EXPENSES_TITLE = "Расходы по категориям";
const BUDGETS_TITLE = "Бюджеты месяца";
const BUDGETS_LINK_TEXT = "Все бюджеты месяца";
const GOALS_TITLE = "Цели";
const GOALS_LINK_TEXT = "Все цели";
// Заглушка повторяет типичный месяц: три бюджета и две цели
const BUDGET_SKELETON_COUNT = 3;
const GOAL_SKELETON_COUNT = 2;

const session = useSessionStore();
const accountsQuery = useAccountsQuery();
const categoriesQuery = useCategoriesQuery();

const timeZone = computed(() => session.currentUser?.timeZone ?? FALLBACK_TIME_ZONE);
// Текущий месяц считается по часовому поясу из профиля, как и на сервере
const currentMonth = computed(() => readMonthOfDate(readTodayInTimeZone(timeZone.value)));
const month = ref(currentMonth.value);

const period = computed<SummaryPeriod>(() => buildMonthPeriod(month.value));

const { data, error, isError, isPending, refetch } = useSummaryQuery(period);
const isMonthLoaded = computed(() => data.value !== undefined);

useAdjacentMonthsPrefetch(month, isMonthLoaded, useSummaryPrefetch());

// Ссылка на бюджеты открывает тот же месяц, что выбран на сводке
const budgetsRoute = computed(() => ({ name: BUDGETS_ROUTE_NAME, query: { month: month.value } }));

const categoriesById = computed(() => new Map((categoriesQuery.data.value ?? []).map((category) => [category.id, category])));
const accounts = computed(() => accountsQuery.data.value?.items ?? []);
const hasAccounts = computed(() => accounts.value.length > 0);
const hasForeignAccounts = computed(() => accounts.value.some((account) => isForeignCurrency(account.currency)));
const totalBalanceText = computed(() => formatMoney(data.value?.totalBalance ?? "0.00", SUMMARY_CURRENCY));
const incomeText = computed(() => formatMoney(data.value?.incomeTotal ?? "0.00", SUMMARY_CURRENCY));
const expenseText = computed(() => formatMoney(data.value?.expenseTotal ?? "0.00", SUMMARY_CURRENCY));
// Курсовая разница в доходы и расходы не входит: она видна отдельной строкой под итогами, если за месяц не равна нулю
const exchangeDifference = computed(() => describeExchangeDifference(data.value?.exchangeDifference ?? "0.00"));
const balanceNote = computed(() => buildBalanceNote(hasForeignAccounts.value));
const budgets = computed(() => data.value?.budgets ?? []);
const goals = computed(() => data.value?.goals ?? []);

const expenseSlices = computed<ExpenseSlice[]>(() => {
    const expenses = data.value?.expensesByCategory ?? [];

    return expenses.map((expense) => ({ categoryId: expense.categoryId, name: readCategoryName(expense.categoryId), amount: expense.amount }));
});

const isLoading = computed(() => isPending.value || accountsQuery.isPending.value || categoriesQuery.isPending.value);
const isLoadingVisible = useDelayedFlag(isLoading, STEADY_INDICATOR_OPTIONS);
const isSkeletonShown = computed(() => isLoading.value || isLoadingVisible.value);
const skeletonClasses = computed(() => ({ "skeleton-waiting": !isLoadingVisible.value }));

// Строка о пересчёте валют зависит от счетов, а счета могут прийти посреди загрузки. Решение принимается, когда заглушка
// становится видимой, иначе она выросла бы на глазах. Пока счета неизвестны, место под строку остаётся: она есть у всех,
// кто ведёт счёт в валюте, и у демонстрационных данных
const hasForeignNoteInSkeleton = ref(true);
const skeletonBalanceNote = computed(() => buildBalanceNote(hasForeignNoteInSkeleton.value));

watch(isLoadingVisible, (isVisible) => {
    if (isVisible) {
        hasForeignNoteInSkeleton.value = accountsQuery.data.value === undefined || hasForeignAccounts.value;
    }
});

// Сорвавшееся фоновое обновление не прячет уже загруженную сводку: она остаётся на экране с пометкой
const hasData = computed(() => data.value !== undefined && accountsQuery.data.value !== undefined && categoriesQuery.data.value !== undefined);
const hasError = computed(() => isError.value || accountsQuery.isError.value || categoriesQuery.isError.value);
const hasLoadError = computed(() => hasError.value && !hasData.value);
const hasRefreshError = computed(() => hasError.value && hasData.value);
const loadErrorText = computed(() => describeError(error.value ?? accountsQuery.error.value ?? categoriesQuery.error.value));
const refreshErrorText = computed(() => `${STALE_DATA_TEXT}. ${loadErrorText.value}`);

// Пояснение к общему балансу одной строкой: на какой день он посчитан и как учтена валюта
function buildBalanceNote(hasForeignNote: boolean): string {
    return hasForeignNote ? `${BALANCE_HINT}. ${FOREIGN_BALANCE_NOTE}` : BALANCE_HINT;
}

function readCategoryName(categoryId: number): string {
    return categoriesById.value.get(categoryId)?.name ?? MISSING_NAME;
}

function formatRubles(amount: string): string {
    return formatMoney(amount, SUMMARY_CURRENCY);
}

function readBudgetShare(budget: Budget): number {
    return calculateShare(budget.spentAmount, budget.limitAmount);
}

function readBudgetBarClass(budget: Budget): Record<string, boolean> {
    return { "summary-list__bar--exceeded": budget.isExceeded };
}

// Полоса не шире ста процентов, а подпись для экранного диктора называет настоящую долю, в том числе при превышении
function readBudgetLabel(budget: Budget): string {
    const percent = calculatePercent(budget.spentAmount, budget.limitAmount);

    return `${readCategoryName(budget.categoryId)}: потрачено ${percent}${NON_BREAKING_SPACE}% лимита`;
}

function readGoalBarValue(goal: Goal): number {
    return Math.min(goal.progressPercent, FULL_PERCENT);
}

function readGoalPercent(goal: Goal): string {
    return `${goal.progressPercent}${NON_BREAKING_SPACE}%`;
}

function readBudgetName(budget: Budget): string {
    return readCategoryName(budget.categoryId);
}

function readGoalBarClass(goal: Goal): Record<string, boolean> {
    return { "summary-list__bar--reached": goal.isReached };
}

function readGoalLabel(goal: Goal): string {
    return `${goal.name}: накоплено ${readGoalPercent(goal)} цели`;
}

function retryLoading(): void {
    void refetch();
    void accountsQuery.refetch();
    void categoriesQuery.refetch();
}
</script>

<template>
    <div class="summary-page">
        <header class="page-heading">
            <h1 class="page-heading__title">Сводка</h1>
        </header>

        <MonthSwitcher v-model:month="month" :current-month="currentMonth" :title-id="MONTH_TITLE_ID" />
        <LoadingStatus :is-active="isLoadingVisible" text="Загрузка сводки…" />

        <div v-if="isSkeletonShown" class="summary-page__skeleton" :class="skeletonClasses" aria-hidden="true">
            <div class="summary-figures-block">
                <div class="summary-figures">
                    <div class="summary-figure">
                        <p class="summary-figure__label">{{ BALANCE_LABEL }}</p>
                        <SkeletonText class="summary-figure__value" width="10rem" />
                        <InfoNote>{{ skeletonBalanceNote }}</InfoNote>
                    </div>
                    <div v-for="label in MONTH_FIGURE_LABELS" :key="label" class="summary-figure">
                        <p class="summary-figure__label">{{ label }}</p>
                        <SkeletonText class="summary-figure__value" width="9rem" />
                    </div>
                </div>
                <InfoNote>{{ TRANSFERS_NOTE }}</InfoNote>
            </div>

            <div class="summary-panel">
                <p class="summary-panel__title">{{ EXPENSES_TITLE }}</p>
                <ExpenseChartSkeleton />
            </div>

            <!-- Ссылки появятся с данными, а пока их текст невидим и только держит место, чтобы заголовок переносился так же -->
            <div class="summary-columns">
                <div class="summary-panel">
                    <div class="summary-panel__heading">
                        <p class="summary-panel__title">{{ BUDGETS_TITLE }}</p>
                        <span class="summary-panel__link-placeholder">{{ BUDGETS_LINK_TEXT }}</span>
                    </div>
                    <SummaryListSkeleton :item-count="BUDGET_SKELETON_COUNT" name-width="5rem">
                        <template #value>
                            <SkeletonText width="5.125rem" />
                            <span>из</span>
                            <SkeletonText width="5.125rem" />
                        </template>
                    </SummaryListSkeleton>
                </div>
                <div class="summary-panel">
                    <div class="summary-panel__heading">
                        <p class="summary-panel__title">{{ GOALS_TITLE }}</p>
                        <span class="summary-panel__link-placeholder">{{ GOALS_LINK_TEXT }}</span>
                    </div>
                    <SummaryListSkeleton :item-count="GOAL_SKELETON_COUNT" name-width="8rem">
                        <template #value>
                            <SkeletonText width="2.5rem" />
                        </template>
                        <template #note>
                            <span>Осталось</span>
                            <SkeletonText width="5.5rem" />
                            <span>до</span>
                            <SkeletonText width="5.625rem" />
                        </template>
                    </SummaryListSkeleton>
                </div>
            </div>
        </div>

        <div v-else-if="hasLoadError" class="state-card">
            <Message severity="error" :closable="false">{{ loadErrorText }}</Message>
            <Button label="Повторить" severity="secondary" outlined @click="retryLoading" />
        </div>

        <div v-else-if="!hasAccounts" class="state-card">
            <p class="state-card__title">Счетов пока нет</p>
            <p class="state-card__text">Добавьте первый счёт, и здесь появятся баланс, доходы, расходы и структура трат</p>
            <RouterLink :to="ACCOUNTS_ROUTE">Перейти к счетам</RouterLink>
        </div>

        <template v-else>
            <Message v-if="hasRefreshError" severity="warn" :closable="false">
                <div class="inline-notice">
                    <span>{{ refreshErrorText }}</span>
                    <Button label="Повторить" size="small" severity="secondary" outlined @click="retryLoading" />
                </div>
            </Message>

            <div class="summary-figures-block">
                <section class="summary-figures" :aria-labelledby="MONTH_TITLE_ID">
                    <div class="summary-figure">
                        <p class="summary-figure__label">{{ BALANCE_LABEL }}</p>
                        <p class="summary-figure__value money">{{ allowBreaksBetweenGroups(totalBalanceText) }}</p>
                        <InfoNote>{{ balanceNote }}</InfoNote>
                    </div>
                    <div class="summary-figure">
                        <p class="summary-figure__label">{{ INCOME_LABEL }}</p>
                        <p class="summary-figure__value summary-figure__value--income money">{{ allowBreaksBetweenGroups(incomeText) }}</p>
                    </div>
                    <div class="summary-figure">
                        <p class="summary-figure__label">{{ EXPENSE_LABEL }}</p>
                        <p class="summary-figure__value money">{{ allowBreaksBetweenGroups(expenseText) }}</p>
                    </div>
                </section>

                <InfoNote>{{ TRANSFERS_NOTE }}</InfoNote>
                <p v-if="exchangeDifference" class="summary-figures-block__note">
                    Курсовая разница за месяц: {{ exchangeDifference.label }} <span class="money">{{ exchangeDifference.amountText }}</span>,
                    в доходы и расходы не входит
                </p>
            </div>

            <section class="summary-panel" aria-labelledby="summary-expenses-title">
                <h2 id="summary-expenses-title" class="summary-panel__title">{{ EXPENSES_TITLE }}</h2>
                <ExpenseChart v-if="expenseSlices.length > 0" :slices="expenseSlices" />
                <ExpenseChartEmpty v-else />
            </section>

            <div class="summary-columns">
                <section class="summary-panel" aria-labelledby="summary-budgets-title">
                    <div class="summary-panel__heading">
                        <h2 id="summary-budgets-title" class="summary-panel__title">{{ BUDGETS_TITLE }}</h2>
                        <RouterLink :to="budgetsRoute">{{ BUDGETS_LINK_TEXT }}</RouterLink>
                    </div>

                    <ul v-if="budgets.length > 0" class="summary-list">
                        <li v-for="budget in budgets" :key="budget.id" class="summary-list__item">
                            <div class="summary-list__line">
                                <span class="summary-list__name" :title="readBudgetName(budget)">{{ readBudgetName(budget) }}</span>
                                <span>
                                    <span class="money">{{ formatRubles(budget.spentAmount) }}</span> из
                                    <span class="money">{{ formatRubles(budget.limitAmount) }}</span>
                                </span>
                            </div>
                            <ProgressBar
                                class="summary-list__bar"
                                :class="readBudgetBarClass(budget)"
                                :value="readBudgetShare(budget)"
                                :show-value="false"
                                :aria-label="readBudgetLabel(budget)"
                            />
                            <p v-if="budget.isExceeded" class="summary-list__alert">
                                <svg class="summary-list__icon" viewBox="0 0 16 16" aria-hidden="true">
                                    <path d="M8 2.5l6 11H2z" />
                                    <path d="M8 6.5v3M8 11.75v.25" />
                                </svg>
                                <span>Лимит превышен</span>
                            </p>
                        </li>
                    </ul>
                    <p v-else class="summary-panel__empty">Бюджетов на этот месяц нет</p>
                </section>

                <section class="summary-panel" aria-labelledby="summary-goals-title">
                    <div class="summary-panel__heading">
                        <h2 id="summary-goals-title" class="summary-panel__title">{{ GOALS_TITLE }}</h2>
                        <RouterLink :to="GOALS_ROUTE">{{ GOALS_LINK_TEXT }}</RouterLink>
                    </div>

                    <ul v-if="goals.length > 0" class="summary-list">
                        <li v-for="goal in goals" :key="goal.id" class="summary-list__item">
                            <div class="summary-list__line">
                                <span class="summary-list__name" :title="goal.name">{{ goal.name }}</span>
                                <span class="money">{{ readGoalPercent(goal) }}</span>
                            </div>
                            <ProgressBar
                                class="summary-list__bar"
                                :class="readGoalBarClass(goal)"
                                :value="readGoalBarValue(goal)"
                                :show-value="false"
                                :aria-label="readGoalLabel(goal)"
                            />
                            <p v-if="goal.isReached" class="summary-list__note summary-list__note--reached">Цель достигнута</p>
                            <!-- Дата в классе money не разрывается по дефису на конце строки -->
                            <p v-else-if="goal.isOverdue" class="summary-list__note summary-list__note--overdue">
                                Срок <span class="money">{{ goal.deadline }}</span> вышел
                            </p>
                            <p v-else class="summary-list__note">
                                Осталось <span class="money">{{ formatRubles(goal.remainingAmount) }}</span> до
                                <span class="money">{{ goal.deadline }}</span>
                            </p>
                        </li>
                    </ul>
                    <p v-else class="summary-panel__empty">Целей пока нет</p>
                </section>
            </div>
        </template>
    </div>
</template>

<style scoped>
.summary-page {
    display: grid;
    gap: 1.5rem;
}

.summary-page .page-heading {
    margin-bottom: 0;
}

/* Заглушка повторяет страницу: итоги, панель диаграммы и две колонки с теми же интервалами */
.summary-page__skeleton {
    display: grid;
    gap: 1.5rem;
}

.summary-figures {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
    gap: 1rem;
}

/* Колонки заданы явно: неявная колонка сетки росла бы по самому длинному названию и выталкивала панель за край */
.summary-figure,
.summary-panel {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    align-content: start;
    gap: 0.375rem;
    min-width: 0;
    padding: 1.125rem 1.25rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-large);
    background: var(--color-surface);
}

.summary-panel {
    gap: 1rem;
}

.summary-figure__label,
.summary-panel__title {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
    font-weight: 600;
}

.summary-figure__value {
    font-size: 1.5rem;
    font-weight: 700;
    line-height: 1.2;
    /* Сумма на 12 знаков шире карточки на узком экране: вместо прокрутки страницы вбок она переносится на вторую строку
       между группами разрядов (allowBreaksBetweenGroups) */
    white-space: normal;
}

.summary-figure__value--income {
    color: var(--color-success);
}

.summary-panel__empty {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

/* Колонка не шире экрана: при крупном шрифте браузера 18rem на телефоне не поместились бы */
.summary-columns {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(18rem, 100%), 1fr));
    gap: 1rem;
}

/* Текст ссылки в заглушке невидим: он держит ширину будущей ссылки, а нажать на него нельзя */
.summary-panel__link-placeholder {
    visibility: hidden;
}

.summary-panel__heading {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.5rem 1rem;
}

.summary-list {
    display: grid;
    gap: 1rem;
    margin: 0;
    padding: 0;
    list-style: none;
}

.summary-list__item {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.375rem;
}

.summary-list__line {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.25rem 1rem;
}

.summary-list__name {
    min-width: 0;
    overflow: hidden;
    font-weight: 600;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.summary-list__bar {
    height: 0.375rem;
}

.summary-list__bar--exceeded :deep(.p-progressbar-value) {
    background: var(--color-danger);
}

.summary-list__bar--reached :deep(.p-progressbar-value) {
    background: var(--color-success);
}

/* Пояснение относится к карточкам доходов и расходов, поэтому стоит к ним ближе, чем к следующей панели */
.summary-figures-block {
    display: grid;
    gap: 0.5rem;
}

.summary-figures-block__note {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

.summary-list__alert {
    display: flex;
    align-items: center;
    gap: 0.375rem;
    color: var(--color-danger);
    font-size: 0.875rem;
    font-weight: 600;
}

.summary-list__icon {
    width: 1rem;
    height: 1rem;
    flex-shrink: 0;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.summary-list__note {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

.summary-list__note--reached {
    color: var(--color-success);
    font-weight: 600;
}

.summary-list__note--overdue {
    color: var(--color-warning);
    font-weight: 600;
}

@media (max-width: 40rem) {
    .summary-figure__value {
        font-size: 1.375rem;
    }
}
</style>
