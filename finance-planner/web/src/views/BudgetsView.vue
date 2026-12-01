<script setup lang="ts">
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import { useConfirm } from "primevue/useconfirm";
import { computed, ref } from "vue";

import BudgetCard from "../components/BudgetCard.vue";
import BudgetDialog from "../components/BudgetDialog.vue";
import CategoriesDialog from "../components/CategoriesDialog.vue";
import { useBudgetMutations, useBudgetsQuery } from "../composables/useBudgets";
import { useBusyIds } from "../composables/useBusyIds";
import { useCategoriesQuery } from "../composables/useCategories";
import { useDelayedFlag } from "../composables/useDelayedFlag";
import { useNotifier } from "../composables/useNotifier";
import { describeError } from "../services/apiClient";
import { useSessionStore } from "../stores/session";
import type { Budget } from "../types/planning";
import { readTodayInTimeZone } from "../utils/dates";
import { formatMonthName, readMonthOfDate, shiftMonth } from "../utils/months";

const SKELETON_CARD_COUNT = 3;
const FALLBACK_TIME_ZONE = "UTC";
const MISSING_NAME = "нет данных";
const CANCEL_BUTTON = { label: "Отмена", severity: "secondary", outlined: true };
const STALE_DATA_TEXT = "Список не обновился, на экране прежние данные";
const MONTH_TITLE_ID = "budgets-month-title";

const session = useSessionStore();
const confirm = useConfirm();
const { notifyError, notifyInfo, notifySuccess } = useNotifier();
const categoriesQuery = useCategoriesQuery();
const { copyMutation, deleteMutation } = useBudgetMutations();
const { busyIds: busyBudgetIds, markBusy, releaseBusy } = useBusyIds();

const timeZone = computed(() => session.currentUser?.timeZone ?? FALLBACK_TIME_ZONE);
// Текущий месяц считается по часовому поясу из профиля, как и на сервере
const currentMonth = computed(() => readMonthOfDate(readTodayInTimeZone(timeZone.value)));
const month = ref(currentMonth.value);
const isBudgetDialogOpen = ref(false);
const isCategoriesDialogOpen = ref(false);
const editedBudget = ref<Budget | null>(null);

const { data, error, isError, isPending, refetch } = useBudgetsQuery(month);

const budgets = computed(() => data.value?.items ?? []);
const categories = computed(() => categoriesQuery.data.value ?? []);
const categoriesById = computed(() => new Map(categories.value.map((category) => [category.id, category])));
const takenCategoryIds = computed<ReadonlySet<number>>(() => new Set(budgets.value.map((budget) => budget.categoryId)));
const expenseCategoryCount = computed(() => categories.value.filter((category) => category.kind === "expense").length);
const hasFreeCategories = computed(() => expenseCategoryCount.value > takenCategoryIds.value.size);
const monthName = computed(() => formatMonthName(month.value));
const previousMonthName = computed(() => formatMonthName(shiftMonth(month.value, -1)));
const isCurrentMonth = computed(() => month.value === currentMonth.value);
const hasBudgets = computed(() => budgets.value.length > 0);
const isCopying = computed(() => copyMutation.isPending.value);
const isCopyingVisible = useDelayedFlag(isCopying);

const isLoading = computed(() => isPending.value || categoriesQuery.isPending.value);
const isLoadingVisible = useDelayedFlag(isLoading);

// Сорвавшееся фоновое обновление не прячет уже загруженный список: он остаётся на экране с пометкой
const hasData = computed(() => data.value !== undefined && categoriesQuery.data.value !== undefined);
const hasLoadError = computed(() => (isError.value || categoriesQuery.isError.value) && !hasData.value);
const hasRefreshError = computed(() => (isError.value || categoriesQuery.isError.value) && hasData.value);
const loadErrorText = computed(() => describeError(error.value ?? categoriesQuery.error.value));
const refreshErrorText = computed(() => `${STALE_DATA_TEXT}. ${loadErrorText.value}`);

function readCategoryName(budget: Budget): string {
    return categoriesById.value.get(budget.categoryId)?.name ?? MISSING_NAME;
}

function showMonth(offset: number): void {
    month.value = shiftMonth(month.value, offset);
}

function showCurrentMonth(): void {
    month.value = currentMonth.value;
}

function openCreateDialog(): void {
    editedBudget.value = null;
    isBudgetDialogOpen.value = true;
}

function openEditDialog(budget: Budget): void {
    editedBudget.value = budget;
    isBudgetDialogOpen.value = true;
}

function openCategoriesDialog(): void {
    isCategoriesDialogOpen.value = true;
}

function retryLoading(): void {
    void refetch();
    void categoriesQuery.refetch();
}

async function copyFromPreviousMonth(): Promise<void> {
    try {
        const copiedBudgets = await copyMutation.mutateAsync({ sourceMonth: shiftMonth(month.value, -1), targetMonth: month.value });

        if (copiedBudgets.length === 0) {
            notifyInfo("Переносить нечего", `Лимиты месяца «${previousMonthName.value}» уже есть здесь или их не задавали`);

            return;
        }

        notifySuccess(`Перенесено лимитов: ${copiedBudgets.length}`);
    } catch (copyError) {
        notifyError(copyError);
    }
}

async function removeBudget(budget: Budget): Promise<void> {
    markBusy(budget.id);

    try {
        await deleteMutation.mutateAsync(budget.id);
        notifySuccess("Бюджет удалён");
    } catch (removalError) {
        notifyError(removalError);
    } finally {
        releaseBusy(budget.id);
    }
}

function confirmRemoval(budget: Budget): void {
    confirm.require({
        header: "Удалить бюджет?",
        message: `Лимит категории «${readCategoryName(budget)}» на ${monthName.value.toLowerCase()} будет удалён. Операции останутся на месте`,
        acceptProps: { label: "Удалить бюджет", severity: "danger" },
        rejectProps: CANCEL_BUTTON,
        defaultFocus: "reject",
        accept: () => void removeBudget(budget),
    });
}
</script>

<template>
    <div class="budgets-page">
        <header class="page-heading">
            <h1 class="page-heading__title">Бюджеты</h1>
            <div class="page-heading__actions">
                <Button label="Добавить бюджет" :disabled="isLoading || !hasFreeCategories" @click="openCreateDialog" />
                <Button label="Категории" severity="secondary" outlined @click="openCategoriesDialog" />
            </div>
        </header>

        <div class="month-switcher" role="group" aria-label="Выбор месяца">
            <Button severity="secondary" text rounded aria-label="Предыдущий месяц" title="Предыдущий месяц" @click="showMonth(-1)">
                <template #icon>
                    <svg class="month-switcher__icon" viewBox="0 0 16 16" aria-hidden="true">
                        <path d="M10 3L5 8l5 5" />
                    </svg>
                </template>
            </Button>
            <h2 :id="MONTH_TITLE_ID" class="month-switcher__title" aria-live="polite">{{ monthName }}</h2>
            <Button severity="secondary" text rounded aria-label="Следующий месяц" title="Следующий месяц" @click="showMonth(1)">
                <template #icon>
                    <svg class="month-switcher__icon" viewBox="0 0 16 16" aria-hidden="true">
                        <path d="M6 3l5 5-5 5" />
                    </svg>
                </template>
            </Button>
            <Button v-if="!isCurrentMonth" label="Текущий месяц" size="small" severity="secondary" text @click="showCurrentMonth" />
        </div>

        <div v-if="isLoading" class="budgets-grid" :aria-busy="true" aria-label="Загрузка бюджетов">
            <template v-if="isLoadingVisible">
                <Skeleton v-for="index in SKELETON_CARD_COUNT" :key="index" height="9rem" border-radius="0.875rem" />
            </template>
        </div>

        <div v-else-if="hasLoadError" class="state-card">
            <Message severity="error" :closable="false">{{ loadErrorText }}</Message>
            <Button label="Повторить" severity="secondary" outlined @click="retryLoading" />
        </div>

        <template v-else>
            <Message v-if="hasRefreshError" severity="warn" :closable="false">
                <div class="inline-notice">
                    <span>{{ refreshErrorText }}</span>
                    <Button label="Повторить" size="small" severity="secondary" outlined @click="retryLoading" />
                </div>
            </Message>

            <div v-if="!hasBudgets" class="state-card">
                <p class="state-card__title">Бюджетов на этот месяц нет</p>
                <p class="state-card__text">Задайте лимит расходов по категории или перенесите лимиты из прошлого месяца</p>
                <div class="page-heading__actions">
                    <Button label="Добавить бюджет" :disabled="!hasFreeCategories" @click="openCreateDialog" />
                    <Button
                        label="Перенести из прошлого месяца"
                        severity="secondary"
                        outlined
                        :loading="isCopyingVisible"
                        :disabled="isCopying"
                        @click="copyFromPreviousMonth"
                    />
                </div>
            </div>

            <template v-else>
                <section class="budgets-grid" :aria-labelledby="MONTH_TITLE_ID">
                    <BudgetCard
                        v-for="budget in budgets"
                        :key="budget.id"
                        :budget="budget"
                        :category-name="readCategoryName(budget)"
                        :is-busy="busyBudgetIds.has(budget.id)"
                        @edit="openEditDialog"
                        @remove="confirmRemoval"
                    />
                </section>

                <div>
                    <Button
                        label="Добавить недостающие лимиты из прошлого месяца"
                        severity="secondary"
                        text
                        :loading="isCopyingVisible"
                        :disabled="isCopying"
                        @click="copyFromPreviousMonth"
                    />
                </div>
            </template>
        </template>

        <BudgetDialog
            v-model:visible="isBudgetDialogOpen"
            :budget="editedBudget"
            :month="month"
            :categories="categories"
            :taken-category-ids="takenCategoryIds"
        />

        <CategoriesDialog v-model:visible="isCategoriesDialogOpen" :categories="categories" />
    </div>
</template>

<style scoped>
.budgets-page {
    display: grid;
    gap: 1.5rem;
}

.budgets-page .page-heading {
    margin-bottom: 0;
}

.month-switcher {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
}

.month-switcher__title {
    min-width: 9.5rem;
    font-size: 1.125rem;
    font-weight: 600;
    text-align: center;
}

.month-switcher__icon {
    width: 1rem;
    height: 1rem;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.75;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.budgets-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(17rem, 1fr));
    gap: 1rem;
}
</style>
