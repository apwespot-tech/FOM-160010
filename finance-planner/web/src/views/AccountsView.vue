<script setup lang="ts">
import Button from "primevue/button";
import Message from "primevue/message";
import { useConfirm } from "primevue/useconfirm";
import { computed, ref } from "vue";

import AccountCard from "../components/AccountCard.vue";
import AccountDialog from "../components/AccountDialog.vue";
import InfoNote from "../components/InfoNote.vue";
import LoadingStatus from "../components/LoadingStatus.vue";
import AccountCardSkeleton from "../components/skeletons/AccountCardSkeleton.vue";
import SkeletonText from "../components/skeletons/SkeletonText.vue";
import { useAccountMutations, useAccountsQuery } from "../composables/useAccounts";
import { useBusyIds } from "../composables/useBusyIds";
import { STEADY_INDICATOR_OPTIONS, useDelayedFlag } from "../composables/useDelayedFlag";
import { useNotifier } from "../composables/useNotifier";
import { usePageHeadingFocus } from "../composables/usePageHeadingFocus";
import { ApiError, describeError } from "../services/apiClient";
import type { Account } from "../types/ledger";
import { FOREIGN_BALANCE_NOTE, isForeignCurrency, RUBLE_CURRENCY } from "../utils/currencies";
import { allowBreaksBetweenGroups, formatMoney } from "../utils/money";

const SKELETON_CARD_COUNT = 3;
// Подписи итоговой карточки и группы заглушка показывает настоящим текстом, как и готовая страница
const TOTAL_BALANCE_LABEL = "Общий баланс";
const ACTIVE_SECTION_TITLE = "Действующие";
const ARCHIVED_NOTE = "Со счетами в архиве";
const CANCEL_BUTTON = { label: "Отмена", severity: "secondary", outlined: true };
const STALE_DATA_TEXT = "Список не обновился, на экране прежние данные";
const PAGE_HEADING_REF = "pageHeading";
const ARCHIVE_RULES_TEXT = "Регулярные операции счёта выключатся, после возврата из архива их включают заново";
// Сервер в этом случае предлагает перенести счёт в архив, но счёт уже там
const ARCHIVED_ACCOUNT_IN_USE_TEXT = "Счёт нельзя удалить: на него ссылаются операции, правила или цель. Он уже в архиве и скрыт из выбора";

const { data, error, isError, isPending, refetch } = useAccountsQuery();
const { deleteMutation, updateMutation } = useAccountMutations();
const { busyIds: busyAccountIds, markBusy, releaseBusy } = useBusyIds();
const { focusHeading } = usePageHeadingFocus(PAGE_HEADING_REF);
const confirm = useConfirm();
const { notifyError, notifyFailure, notifySuccess } = useNotifier();

const isDialogOpen = ref(false);
const editedAccount = ref<Account | null>(null);

const isLoadingVisible = useDelayedFlag(isPending, STEADY_INDICATOR_OPTIONS);
const isSkeletonShown = computed(() => isPending.value || isLoadingVisible.value);
const skeletonClasses = computed(() => ({ "skeleton-waiting": !isLoadingVisible.value }));
const accounts = computed(() => data.value?.items ?? []);
const activeAccounts = computed(() => accounts.value.filter((account) => !account.isArchived));
const archivedAccounts = computed(() => accounts.value.filter((account) => account.isArchived));
const hasAccounts = computed(() => accounts.value.length > 0);
// Общий баланс API отдаёт в рублях
const totalBalanceText = computed(() => formatMoney(data.value?.totalBalance ?? "0.00", RUBLE_CURRENCY));
const hasForeignAccounts = computed(() => accounts.value.some((account) => isForeignCurrency(account.currency)));
// Пояснение к общему балансу одной строкой: учтены ли счета в архиве и как пересчитана валюта
const totalNote = computed(() => {
    const notes: string[] = [];

    if (archivedAccounts.value.length > 0) {
        notes.push(ARCHIVED_NOTE);
    }

    if (hasForeignAccounts.value) {
        notes.push(FOREIGN_BALANCE_NOTE);
    }

    return notes.join(". ");
});

const loadErrorText = computed(() => describeError(error.value));
const refreshErrorText = computed(() => `${STALE_DATA_TEXT}. ${loadErrorText.value}`);

// Сорвавшееся фоновое обновление не прячет уже загруженный список: он остаётся на экране с пометкой
const hasData = computed(() => data.value !== undefined);
const hasLoadError = computed(() => isError.value && !hasData.value);
const hasRefreshError = computed(() => isError.value && hasData.value);

function openCreateDialog(): void {
    editedAccount.value = null;
    isDialogOpen.value = true;
}

function openEditDialog(account: Account): void {
    editedAccount.value = account;
    isDialogOpen.value = true;
}

function retryLoading(): void {
    void refetch();
}

async function archiveAccount(account: Account): Promise<void> {
    markBusy(account.id);

    try {
        await updateMutation.mutateAsync({ accountId: account.id, changes: { isArchived: true } });
        notifySuccess("Счёт перенесён в архив");
    } catch (archiveError) {
        notifyError(archiveError);
    } finally {
        releaseBusy(account.id);
    }
}

// Перенос в архив выключает правила счёта, а возврат их обратно не включает: подтверждение говорит об этом заранее
function offerArchive(account: Account, reason: string): void {
    confirm.require({
        header: "Перенести счёт в архив?",
        message: `${reason}. ${ARCHIVE_RULES_TEXT}`,
        acceptProps: { label: "Перенести в архив" },
        rejectProps: CANCEL_BUTTON,
        defaultFocus: "reject",
        accept: () => void archiveAccount(account),
    });
}

function showRemovalError(account: Account, removalError: unknown): void {
    const isAccountInUse = removalError instanceof ApiError && removalError.code === "account_in_use";

    if (!isAccountInUse) {
        notifyError(removalError);

        return;
    }

    if (account.isArchived) {
        notifyFailure(ARCHIVED_ACCOUNT_IN_USE_TEXT);

        return;
    }

    offerArchive(account, removalError.message);
}

async function removeAccount(account: Account): Promise<void> {
    markBusy(account.id);

    try {
        await deleteMutation.mutateAsync(account.id);
        notifySuccess("Счёт удалён");
        focusHeading();
    } catch (removalError) {
        showRemovalError(account, removalError);
    } finally {
        releaseBusy(account.id);
    }
}

function confirmRemoval(account: Account): void {
    confirm.require({
        header: "Удалить счёт?",
        message: `Счёт «${account.name}» будет удалён без возможности восстановления`,
        acceptProps: { label: "Удалить счёт", severity: "danger" },
        rejectProps: CANCEL_BUTTON,
        defaultFocus: "reject",
        accept: () => void removeAccount(account),
    });
}
</script>

<template>
    <div class="accounts-page">
        <header class="page-heading">
            <h1 ref="pageHeading" class="page-heading__title" tabindex="-1">Счета</h1>
            <Button label="Добавить счёт" @click="openCreateDialog" />
        </header>

        <LoadingStatus :is-active="isLoadingVisible" text="Загрузка счетов…" />

        <div v-if="isSkeletonShown" class="accounts-page__skeleton" :class="skeletonClasses" aria-hidden="true">
            <!-- Строку о пересчёте валют заглушка держит, пока счета неизвестны: она есть у всех, кто ведёт счёт в валюте,
                 и у демонстрационных данных -->
            <div class="total-card">
                <p class="total-card__label">{{ TOTAL_BALANCE_LABEL }}</p>
                <SkeletonText class="total-card__amount" width="12rem" />
                <InfoNote>{{ FOREIGN_BALANCE_NOTE }}</InfoNote>
            </div>
            <div>
                <p class="section-title">{{ ACTIVE_SECTION_TITLE }}</p>
                <div class="accounts-grid">
                    <AccountCardSkeleton v-for="index in SKELETON_CARD_COUNT" :key="index" />
                </div>
            </div>
        </div>

        <div v-else-if="hasLoadError" class="state-card">
            <Message severity="error" :closable="false">{{ loadErrorText }}</Message>
            <div>
                <Button label="Повторить" severity="secondary" outlined @click="retryLoading" />
            </div>
        </div>

        <div v-else-if="!hasAccounts" class="state-card">
            <p class="state-card__title">Счетов пока нет</p>
            <p class="state-card__text">Добавьте первый счёт: карту, наличные или накопительный</p>
            <div>
                <Button label="Добавить счёт" @click="openCreateDialog" />
            </div>
        </div>

        <template v-else>
            <Message v-if="hasRefreshError" severity="warn" :closable="false">
                <div class="inline-notice">
                    <span>{{ refreshErrorText }}</span>
                    <Button label="Повторить" size="small" severity="secondary" outlined @click="retryLoading" />
                </div>
            </Message>

            <section class="total-card" :aria-label="TOTAL_BALANCE_LABEL">
                <p class="total-card__label">{{ TOTAL_BALANCE_LABEL }}</p>
                <p class="total-card__amount money">{{ allowBreaksBetweenGroups(totalBalanceText) }}</p>
                <InfoNote v-if="totalNote">{{ totalNote }}</InfoNote>
            </section>

            <section v-if="activeAccounts.length > 0" aria-labelledby="active-accounts-title">
                <h2 id="active-accounts-title" class="section-title">{{ ACTIVE_SECTION_TITLE }}</h2>
                <div class="accounts-grid">
                    <AccountCard
                        v-for="account in activeAccounts"
                        :key="account.id"
                        :account="account"
                        :is-busy="busyAccountIds.has(account.id)"
                        @edit="openEditDialog"
                        @remove="confirmRemoval"
                    />
                </div>
            </section>

            <section v-if="archivedAccounts.length > 0" aria-labelledby="archived-accounts-title">
                <h2 id="archived-accounts-title" class="section-title">Архив</h2>
                <div class="accounts-grid">
                    <AccountCard
                        v-for="account in archivedAccounts"
                        :key="account.id"
                        :account="account"
                        :is-busy="busyAccountIds.has(account.id)"
                        @edit="openEditDialog"
                        @remove="confirmRemoval"
                    />
                </div>
            </section>
        </template>

        <AccountDialog v-model:visible="isDialogOpen" :account="editedAccount" />
    </div>
</template>

<style scoped>
.accounts-page {
    display: grid;
    gap: 1.75rem;
}

.accounts-page .page-heading {
    margin-bottom: 0;
}

/* Заглушка повторяет страницу: итоговая карточка, подпись группы и сетка карточек с теми же интервалами */
.accounts-page__skeleton {
    display: grid;
    gap: 1.75rem;
}

.accounts-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(16rem, 1fr));
    gap: 1rem;
}

.total-card {
    display: grid;
    gap: 0.25rem;
    padding: 1.25rem 1.375rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-large);
    background: var(--color-surface);
}

.total-card__label {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
    font-weight: 600;
}

.total-card__amount {
    font-size: 2rem;
    font-weight: 700;
    line-height: 1.2;
    /* Сумма на 12 знаков шире карточки на узком экране: вместо прокрутки страницы вбок она переносится на вторую строку
       между группами разрядов (allowBreaksBetweenGroups) */
    white-space: normal;
}

@media (max-width: 40rem) {
    .total-card__amount {
        font-size: 1.625rem;
    }
}
</style>
