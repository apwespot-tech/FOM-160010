<script setup lang="ts">
import Button from "primevue/button";
import Message from "primevue/message";
import { useConfirm } from "primevue/useconfirm";
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import BudgetCard from "../components/BudgetCard.vue";
import BudgetDialog from "../components/BudgetDialog.vue";
import CategoriesDialog from "../components/CategoriesDialog.vue";
import InfoNote from "../components/InfoNote.vue";
import LoadingStatus from "../components/LoadingStatus.vue";
import MonthSwitcher from "../components/MonthSwitcher.vue";
import BudgetCardSkeleton from "../components/skeletons/BudgetCardSkeleton.vue";
import { useAdjacentMonthsPrefetch } from "../composables/useAdjacentMonthsPrefetch";
import { useBudgetMutations, useBudgetsPrefetch, useBudgetsQuery } from "../composables/useBudgets";
import { useBusyIds } from "../composables/useBusyIds";
import { useCategoriesQuery } from "../composables/useCategories";
import { STEADY_INDICATOR_OPTIONS, useDelayedFlag } from "../composables/useDelayedFlag";
import { useNotifier } from "../composables/useNotifier";
import { usePageHeadingFocus } from "../composables/usePageHeadingFocus";
import { describeError } from "../services/apiClient";
import { useSessionStore } from "../stores/session";
import type { Budget } from "../types/planning";
import { readTodayInTimeZone } from "../utils/dates";
import { formatMonthNameInText, isValidMonth, readMonthOfDate, shiftMonth } from "../utils/months";

const SKELETON_CARD_COUNT = 3;
const FALLBACK_TIME_ZONE = "UTC";
const MISSING_NAME = "нет данных";
const CANCEL_BUTTON = { label: "Отмена", severity: "secondary", outlined: true };
const STALE_DATA_TEXT = "Список не обновился, на экране прежние данные";
const MONTH_TITLE_ID = "budgets-month-title";
const ADD_HINT_ID = "budgets-add-hint";
const PAGE_HEADING_REF = "pageHeading";

const session = useSessionStore();
const route = useRoute();
const router = useRouter();
const confirm = useConfirm();
const { notifyError, notifyInfo, notifySuccess } = useNotifier();
const categoriesQuery = useCategoriesQuery();
const { copyMutation, deleteMutation } = useBudgetMutations();
const { busyIds: busyBudgetIds, markBusy, releaseBusy } = useBusyIds();
const { focusHeading } = usePageHeadingFocus(PAGE_HEADING_REF);

const timeZone = computed(() => session.currentUser?.timeZone ?? FALLBACK_TIME_ZONE);
// Текущий месяц считается по часовому поясу из профиля, как и на сервере
const currentMonth = computed(() => readMonthOfDate(readTodayInTimeZone(timeZone.value)));
const month = ref(readRouteMonth());
const isBudgetDialogOpen = ref(false);
const isCategoriesDialogOpen = ref(false);
const editedBudget = ref<Budget | null>(null);

const { data, error, isError, isPending, refetch } = useBudgetsQuery(month);
const isMonthLoaded = computed(() => data.value !== undefined);

useAdjacentMonthsPrefetch(month, isMonthLoaded, useBudgetsPrefetch());

const budgets = computed(() => data.value?.items ?? []);
const categories = computed(() => categoriesQuery.data.value ?? []);
const categoriesById = computed(() => new Map(categories.value.map((category) => [category.id, category])));
const takenCategoryIds = computed<ReadonlySet<number>>(() => new Set(budgets.value.map((budget) => budget.categoryId)));
const expenseCategoryCount = computed(() => categories.value.filter((category) => category.kind === "expense").length);
const hasFreeCategories = computed(() => expenseCategoryCount.value > takenCategoryIds.value.size);
const monthName = computed(() => formatMonthNameInText(month.value));
const hasBudgets = computed(() => budgets.value.length > 0);
const isCopying = computed(() => copyMutation.isPending.value);
const isCopyingVisible = useDelayedFlag(isCopying);

const isLoading = computed(() => isPending.value || categoriesQuery.isPending.value);
const isLoadingVisible = useDelayedFlag(isLoading, STEADY_INDICATOR_OPTIONS);
const isSkeletonShown = computed(() => isLoading.value || isLoadingVisible.value);
const skeletonClasses = computed(() => ({ "skeleton-waiting": !isLoadingVisible.value }));

// Сорвавшееся фоновое обновление не прячет уже загруженный список: он остаётся на экране с пометкой
const hasData = computed(() => data.value !== undefined && categoriesQuery.data.value !== undefined);
const hasLoadError = computed(() => (isError.value || categoriesQuery.isError.value) && !hasData.value);
const hasRefreshError = computed(() => (isError.value || categoriesQuery.isError.value) && hasData.value);
const loadErrorText = computed(() => describeError(error.value ?? categoriesQuery.error.value));
const refreshErrorText = computed(() => `${STALE_DATA_TEXT}. ${loadErrorText.value}`);
const isReady = computed(() => !isLoading.value && !hasLoadError.value);
// Недоступная кнопка объясняет себя: бюджеты есть у всех категорий расходов, а новую категорию заводит диалог «Категории»
const isAddHintVisible = computed(() => isReady.value && !hasFreeCategories.value);
const addHintId = computed(() => (isAddHintVisible.value ? ADD_HINT_ID : undefined));

// Ссылка со сводки передаёт выбранный там месяц в адресе. Без него или с неверным значением открывается текущий месяц
function readRouteMonth(): string {
    const queryMonth = route.query.month;
    const isQueryMonthValid = typeof queryMonth === "string" && isValidMonth(queryMonth);

    return isQueryMonthValid ? queryMonth : currentMonth.value;
}

// Месяц на экране следует за адресом: ссылка «Бюджеты» в шапке ведёт на адрес без месяца и открывает текущий месяц,
// а неверное значение сразу заменяется в адресе
function syncMonthWithRoute(): void {
    const routeMonth = readRouteMonth();

    if (month.value !== routeMonth) {
        month.value = routeMonth;
    }

    if (route.query.month !== routeMonth) {
        void router.replace({ query: { ...route.query, month: routeMonth } });
    }
}

watch(() => route.query.month, syncMonthWithRoute);

// Адрес следует за выбранным месяцем: после обновления страницы открывается тот же месяц
watch(month, (selectedMonth) => {
    if (route.query.month !== selectedMonth) {
        void router.replace({ query: { ...route.query, month: selectedMonth } });
    }
});

syncMonthWithRoute();

function readCategoryName(budget: Budget): string {
    return categoriesById.value.get(budget.categoryId)?.name ?? MISSING_NAME;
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
    // Месяцы запоминаются до запроса: пока он идёт, пользователь может перелистнуть страницу на другой месяц
    const targetMonth = month.value;
    const sourceMonth = shiftMonth(targetMonth, -1);
    const sourceMonthName = formatMonthNameInText(sourceMonth);
    const targetMonthName = formatMonthNameInText(targetMonth);

    try {
        const copiedBudgets = await copyMutation.mutateAsync({ sourceMonth, targetMonth });

        if (copiedBudgets.length === 0) {
            notifyInfo("Переносить нечего", `Лимиты за ${sourceMonthName} уже перенесены в ${targetMonthName} или их не задавали`);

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
        focusHeading();
    } catch (removalError) {
        notifyError(removalError);
    } finally {
        releaseBusy(budget.id);
    }
}

function confirmRemoval(budget: Budget): void {
    confirm.require({
        header: "Удалить бюджет?",
        message: `Бюджет категории «${readCategoryName(budget)}» на ${monthName.value} будет удалён. Операции останутся на месте`,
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
            <h1 ref="pageHeading" class="page-heading__title" tabindex="-1">Бюджеты</h1>
            <div class="page-heading__actions">
                <Button label="Добавить бюджет" :disabled="!isReady || !hasFreeCategories" :aria-describedby="addHintId" @click="openCreateDialog" />
                <Button label="Категории" severity="secondary" outlined :disabled="!isReady" @click="openCategoriesDialog" />
            </div>
            <InfoNote v-if="isAddHintVisible" :id="ADD_HINT_ID" class="page-heading__hint">
                У всех категорий расходов уже есть бюджет на этот месяц. Новую категорию добавляет кнопка «Категории»
            </InfoNote>
        </header>

        <MonthSwitcher v-model:month="month" :current-month="currentMonth" :title-id="MONTH_TITLE_ID" />
        <LoadingStatus :is-active="isLoadingVisible" text="Загрузка бюджетов…" />

        <div v-if="isSkeletonShown" class="budgets-grid" :class="skeletonClasses" aria-hidden="true">
            <BudgetCardSkeleton v-for="index in SKELETON_CARD_COUNT" :key="index" />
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
                        :aria-busy="isCopying"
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
                        :aria-busy="isCopying"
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

.budgets-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(17rem, 100%), 1fr));
    gap: 1rem;
}
</style>
