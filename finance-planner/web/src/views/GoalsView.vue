<script setup lang="ts">
import Button from "primevue/button";
import Message from "primevue/message";
import { useConfirm } from "primevue/useconfirm";
import { computed, ref } from "vue";

import GoalCard from "../components/GoalCard.vue";
import GoalDialog from "../components/GoalDialog.vue";
import LoadingStatus from "../components/LoadingStatus.vue";
import GoalCardSkeleton from "../components/skeletons/GoalCardSkeleton.vue";
import { useAccountsQuery } from "../composables/useAccounts";
import { useBusyIds } from "../composables/useBusyIds";
import { STEADY_INDICATOR_OPTIONS, useDelayedFlag } from "../composables/useDelayedFlag";
import { useGoalMutations, useGoalsQuery } from "../composables/useGoals";
import { useNotifier } from "../composables/useNotifier";
import { usePageHeadingFocus } from "../composables/usePageHeadingFocus";
import { describeError } from "../services/apiClient";
import type { Goal } from "../types/planning";

const SKELETON_CARD_COUNT = 3;
const CANCEL_BUTTON = { label: "Отмена", severity: "secondary", outlined: true };
const STALE_DATA_TEXT = "Список не обновился, на экране прежние данные";
const MISSING_NAME = "нет данных";
const PAGE_HEADING_REF = "pageHeading";

const confirm = useConfirm();
const { notifyError, notifySuccess } = useNotifier();
const accountsQuery = useAccountsQuery();
const { data, error, isError, isPending, refetch } = useGoalsQuery();
const { deleteMutation } = useGoalMutations();
const { busyIds: busyGoalIds, markBusy, releaseBusy } = useBusyIds();
const { focusHeading } = usePageHeadingFocus(PAGE_HEADING_REF);

const isDialogOpen = ref(false);
const editedGoal = ref<Goal | null>(null);

const goals = computed(() => data.value ?? []);
const accounts = computed(() => accountsQuery.data.value?.items ?? []);
const accountsById = computed(() => new Map(accounts.value.map((account) => [account.id, account])));
const takenAccountIds = computed<ReadonlySet<number>>(() => {
    const accountIds = goals.value.map((goal) => goal.accountId);
    const linkedAccountIds = accountIds.filter((accountId): accountId is number => accountId !== null);

    return new Set(linkedAccountIds);
});

const hasGoals = computed(() => goals.value.length > 0);

const isLoading = computed(() => isPending.value || accountsQuery.isPending.value);
const isLoadingVisible = useDelayedFlag(isLoading, STEADY_INDICATOR_OPTIONS);
const isSkeletonShown = computed(() => isLoading.value || isLoadingVisible.value);
const skeletonClasses = computed(() => ({ "skeleton-waiting": !isLoadingVisible.value }));

// Сорвавшееся фоновое обновление не прячет уже загруженный список: он остаётся на экране с пометкой
const hasData = computed(() => data.value !== undefined && accountsQuery.data.value !== undefined);
const hasError = computed(() => isError.value || accountsQuery.isError.value);
const hasLoadError = computed(() => hasError.value && !hasData.value);
const hasRefreshError = computed(() => hasError.value && hasData.value);
const loadErrorText = computed(() => describeError(error.value ?? accountsQuery.error.value));
const refreshErrorText = computed(() => `${STALE_DATA_TEXT}. ${loadErrorText.value}`);

function readAccountName(goal: Goal): string | null {
    if (goal.accountId === null) {
        return null;
    }

    return accountsById.value.get(goal.accountId)?.name ?? MISSING_NAME;
}

function openCreateDialog(): void {
    editedGoal.value = null;
    isDialogOpen.value = true;
}

function openEditDialog(goal: Goal): void {
    editedGoal.value = goal;
    isDialogOpen.value = true;
}

function retryLoading(): void {
    void refetch();
    void accountsQuery.refetch();
}

async function removeGoal(goal: Goal): Promise<void> {
    markBusy(goal.id);

    try {
        await deleteMutation.mutateAsync(goal.id);
        notifySuccess("Цель удалена");
        focusHeading();
    } catch (removalError) {
        notifyError(removalError);
    } finally {
        releaseBusy(goal.id);
    }
}

function confirmRemoval(goal: Goal): void {
    confirm.require({
        header: "Удалить цель?",
        message: `Цель «${goal.name}» будет удалена без возможности восстановления. Деньги на счетах останутся на месте`,
        acceptProps: { label: "Удалить цель", severity: "danger" },
        rejectProps: CANCEL_BUTTON,
        defaultFocus: "reject",
        accept: () => void removeGoal(goal),
    });
}
</script>

<template>
    <div class="goals-page">
        <header class="page-heading">
            <h1 ref="pageHeading" class="page-heading__title" tabindex="-1">Цели</h1>
            <Button label="Добавить цель" :disabled="isLoading" @click="openCreateDialog" />
        </header>

        <LoadingStatus :is-active="isLoadingVisible" text="Загрузка целей…" />

        <div v-if="isSkeletonShown" class="goals-grid" :class="skeletonClasses" aria-hidden="true">
            <GoalCardSkeleton v-for="index in SKELETON_CARD_COUNT" :key="index" />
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

            <div v-if="!hasGoals" class="state-card">
                <p class="state-card__title">Целей пока нет</p>
                <p class="state-card__text">Задайте сумму и срок, а планер посчитает, сколько откладывать в месяц</p>
                <Button label="Добавить цель" @click="openCreateDialog" />
            </div>

            <section v-else class="goals-grid" aria-label="Цели накопления">
                <GoalCard
                    v-for="goal in goals"
                    :key="goal.id"
                    :goal="goal"
                    :account-name="readAccountName(goal)"
                    :is-busy="busyGoalIds.has(goal.id)"
                    @edit="openEditDialog"
                    @remove="confirmRemoval"
                />
            </section>
        </template>

        <GoalDialog v-model:visible="isDialogOpen" :goal="editedGoal" :accounts="accounts" :taken-account-ids="takenAccountIds" />
    </div>
</template>

<style scoped>
.goals-page {
    display: grid;
    gap: 1.5rem;
}

.goals-page .page-heading {
    margin-bottom: 0;
}

/* Колонка не шире экрана: при крупном шрифте браузера 17rem на телефоне не поместились бы */
.goals-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(17rem, 100%), 1fr));
    gap: 1rem;
}
</style>
