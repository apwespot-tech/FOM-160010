<script setup lang="ts">
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import { computed, reactive, ref, watch } from "vue";

import FormField from "./FormField.vue";
import { useAccountMutations } from "../composables/useAccounts";
import { useDelayedFlag } from "../composables/useDelayedFlag";
import { useExchangeRatesQuery } from "../composables/useExchangeRates";
import { useFieldErrors } from "../composables/useFieldErrors";
import { useNotifier } from "../composables/useNotifier";
import { ApiError, describeError, LOST_RESPONSE_DIALOG_HINT } from "../services/apiClient";
import type { Account, AccountKind } from "../types/ledger";
import { readBusyAriaLabel } from "../utils/buttons";
import { describeCurrencyWithCode, listCurrencyOptions, RUBLE_CURRENCY } from "../utils/currencies";
import { buildCloseButtonProps } from "../utils/dialogs";
import { checkRequired } from "../utils/formChecks";
import { buildLabelId } from "../utils/formIds";
import { collectAccountChanges } from "../utils/ledgerChanges";
import { ACCOUNT_KIND_LABELS, ACCOUNT_KIND_OPTIONS } from "../utils/ledgerLabels";
import { describeCurrency, MINUS_SIGN, NON_BREAKING_SPACE, normalizeAmountInput } from "../utils/money";
import { SEARCH_FIELDS } from "../utils/search";

const NAME_MAX_LENGTH = 100;
const DEFAULT_KIND: AccountKind = "card";
const DEFAULT_INITIAL_BALANCE = "0";
const FORM_ID = "account-form";
const NAME_INPUT_ID = "account-name";
const KIND_INPUT_ID = "account-kind";
const KIND_LABEL_ID = buildLabelId(KIND_INPUT_ID);
const CURRENCY_INPUT_ID = "account-currency";
const CURRENCY_LABEL_ID = buildLabelId(CURRENCY_INPUT_ID);
const BALANCE_INPUT_ID = "account-initial-balance";
const ARCHIVE_INPUT_ID = "account-archived";
const ARCHIVE_LABEL = "Счёт в архиве: скрыт из выбора, не принимает новые операции, а его периодические правила выключаются";
const KIND_HINT = "Тип после создания не меняется";
const CURRENCY_HINT = "Валюта после создания не меняется. В списке валюты, по которым уже загружен курс Банка России";
const CURRENCY_LIST_FAILED_TEXT = "Список валют не загрузился, пока можно выбрать только рубль";
const BALANCE_HINT = "Сколько денег было на счёте до первой операции, можно с минусом";
const NAME_TOO_LONG_TEXT = `Название не длиннее ${NAME_MAX_LENGTH}${NON_BREAKING_SPACE}знаков`;
// Пример записан так же, как суммы выводятся на экран: с пробелом между разрядами и знаком минуса. Ввод принимает и дефис
const AMOUNT_FORMAT_TEXT = `Введите сумму числом, например 15${NON_BREAKING_SPACE}000.50 или ${MINUS_SIGN}250`;

interface AccountForm {
    name: string;
    kind: AccountKind;
    currency: string;
    initialBalance: string;
    isArchived: boolean;
}

const props = defineProps<{
    account: Account | null;
}>();

const isVisible = defineModel<boolean>("visible", { required: true });

const { createMutation, updateMutation } = useAccountMutations();
const isCurrencyListNeeded = computed(() => isVisible.value && props.account === null);
const ratesQuery = useExchangeRatesQuery(isCurrencyListNeeded);
const { notifySuccess } = useNotifier();
const {
    clearErrorsOnChange,
    clearFieldErrors,
    describeInput,
    fieldErrors,
    focusFirstInvalidField,
    hasFieldErrors,
    replaceFieldErrors,
    setFieldError,
} = useFieldErrors();

const form = reactive<AccountForm>({
    name: "",
    kind: DEFAULT_KIND,
    currency: RUBLE_CURRENCY,
    initialBalance: DEFAULT_INITIAL_BALANCE,
    isArchived: false,
});

clearErrorsOnChange({
    name: () => form.name,
    kind: () => form.kind,
    currency: () => form.currency,
    initial_balance: () => form.initialBalance,
});

const formError = ref("");
// Сбой списка валют помнится до удачного ответа. Повтор возвращает запрос без данных в состояние pending, и без этого
// сообщение с кнопкой «Повторить» пропадало бы на время повтора вместе с фокусом
const hasCurrencyListFailed = ref(false);

const isEditing = computed(() => props.account !== null);
const header = computed(() => (isEditing.value ? "Изменить счёт" : "Новый счёт"));
const isSaving = computed(() => createMutation.isPending.value || updateMutation.isPending.value);
const isSavingVisible = useDelayedFlag(isSaving);
const saveAriaLabel = computed(() => readBusyAriaLabel(isSavingVisible.value, "Сохранение…"));
const closeButtonProps = computed(() => buildCloseButtonProps(isSaving.value));
const fixedFacts = computed(() => describeFixedFacts(props.account));
const currencyOptions = computed(() => listCurrencyOptions(ratesQuery.data.value ?? []));
const isCurrencyListLoading = computed(() => ratesQuery.isFetching.value && ratesQuery.data.value === undefined);
const isCurrencyListLoadingVisible = useDelayedFlag(isCurrencyListLoading);
const isCurrencyListFailed = computed(() => hasCurrencyListFailed.value && ratesQuery.data.value === undefined);
const isCurrencyRetryRunning = computed(() => isCurrencyListFailed.value && ratesQuery.isFetching.value);
const balanceCurrency = computed(() => props.account?.currency ?? form.currency);
const balanceLabel = computed(() => `Начальный остаток, ${describeCurrency(balanceCurrency.value)}`);
const nameDescription = computed(() => describeInput(NAME_INPUT_ID, "name", { isRequired: true }));
const balanceDescription = computed(() => describeInput(BALANCE_INPUT_ID, "initial_balance", { hasHint: true, isRequired: true }));

// Поле выбора PrimeVue — это span с ролью combobox: связи с подсказкой и ошибкой передаются ему через pass-through
const kindPassThrough = computed(() => ({ label: describeInput(KIND_INPUT_ID, "kind", { hasHint: true, isRequired: true }) }));
const currencyPassThrough = computed(() => ({ label: describeInput(CURRENCY_INPUT_ID, "currency", { hasHint: true, isRequired: true }) }));

function describeFixedFacts(account: Account | null): string {
    if (account === null) {
        return "";
    }

    const currencyText = describeCurrencyWithCode(account.currency);

    return `Тип: ${ACCOUNT_KIND_LABELS[account.kind]}. Валюта: ${currencyText}`;
}

function retryCurrencyList(): void {
    // Фокус переходит на выбор валюты: после удачного повтора сообщение с кнопкой исчезнет, а фокус не потеряется
    document.getElementById(CURRENCY_INPUT_ID)?.focus();
    void ratesQuery.refetch();
}

watch(
    () => ratesQuery.isError.value,
    (isError) => {
        if (isError) {
            hasCurrencyListFailed.value = true;
        }
    },
    { immediate: true },
);

watch(
    () => ratesQuery.data.value,
    (rates) => {
        if (rates !== undefined) {
            hasCurrencyListFailed.value = false;
        }
    },
);

function resetForm(): void {
    const account = props.account;

    form.name = account?.name ?? "";
    form.kind = account?.kind ?? DEFAULT_KIND;
    form.currency = account?.currency ?? RUBLE_CURRENCY;
    form.initialBalance = account?.initialBalance ?? DEFAULT_INITIAL_BALANCE;
    form.isArchived = account?.isArchived ?? false;
    formError.value = "";
    clearFieldErrors();
}

watch(
    isVisible,
    (isOpen) => {
        if (isOpen) {
            resetForm();
        }
    },
    { immediate: true },
);

function checkName(): void {
    const requiredError = checkRequired(form.name);

    if (requiredError !== null) {
        setFieldError("name", requiredError);

        return;
    }

    const isTooLong = form.name.trim().length > NAME_MAX_LENGTH;

    setFieldError("name", isTooLong ? NAME_TOO_LONG_TEXT : null);
}

function checkInitialBalance(): void {
    const isMalformed = normalizeAmountInput(form.initialBalance, true) === null;

    setFieldError("initial_balance", isMalformed ? AMOUNT_FORMAT_TEXT : null);
}

function close(): void {
    isVisible.value = false;
}

function showSaveError(error: unknown): void {
    const hasServerFieldErrors = error instanceof ApiError && Object.keys(error.fieldErrors).length > 0;

    if (hasServerFieldErrors) {
        replaceFieldErrors(error.fieldErrors);
        void focusFirstInvalidField(FORM_ID);

        return;
    }

    formError.value = describeError(error, LOST_RESPONSE_DIALOG_HINT);
}

async function saveAccount(initialBalance: string): Promise<void> {
    const account = props.account;

    if (account === null) {
        await createMutation.mutateAsync({ name: form.name.trim(), kind: form.kind, currency: form.currency, initialBalance });
        notifySuccess("Счёт добавлен");

        return;
    }

    const changes = collectAccountChanges(account, { name: form.name.trim(), initialBalance, isArchived: form.isArchived });
    const hasChanges = Object.keys(changes).length > 0;

    // Без изменений запрос не нужен, диалог просто закрывается
    if (!hasChanges) {
        return;
    }

    await updateMutation.mutateAsync({ accountId: account.id, changes });
    notifySuccess("Счёт сохранён");
}

async function save(): Promise<void> {
    if (isSaving.value) {
        return;
    }

    formError.value = "";
    checkName();
    checkInitialBalance();

    const initialBalance = normalizeAmountInput(form.initialBalance, true);

    if (hasFieldErrors() || initialBalance === null) {
        void focusFirstInvalidField(FORM_ID);

        return;
    }

    try {
        await saveAccount(initialBalance);
        close();
    } catch (error) {
        showSaveError(error);
    }
}
</script>

<template>
    <Dialog v-model:visible="isVisible" :header="header" modal :draggable="false" :close-on-escape="!isSaving" :close-button-props="closeButtonProps">
        <form :id="FORM_ID" class="dialog-form" novalidate @submit.prevent="save">
            <!-- Диалог ставит фокус на первый элемент с autofocus, без него фокус попал бы на крестик закрытия -->
            <FormField label="Название" :input-id="NAME_INPUT_ID" :error="fieldErrors.name" is-required>
                <InputText
                    :id="NAME_INPUT_ID"
                    v-model="form.name"
                    v-bind="nameDescription"
                    :invalid="Boolean(fieldErrors.name)"
                    autofocus
                    fluid
                />
            </FormField>

            <FormField v-if="!isEditing" label="Тип" :input-id="KIND_INPUT_ID" :error="fieldErrors.kind" :hint="KIND_HINT" is-required>
                <Select
                    v-model="form.kind"
                    :input-id="KIND_INPUT_ID"
                    :aria-labelledby="KIND_LABEL_ID"
                    :pt="kindPassThrough"
                    :options="ACCOUNT_KIND_OPTIONS"
                    option-label="label"
                    option-value="value"
                    :invalid="Boolean(fieldErrors.kind)"
                    fluid
                />
            </FormField>

            <FormField
                v-if="!isEditing"
                label="Валюта"
                :input-id="CURRENCY_INPUT_ID"
                :error="fieldErrors.currency"
                :hint="CURRENCY_HINT"
                is-required
            >
                <Select
                    v-model="form.currency"
                    :input-id="CURRENCY_INPUT_ID"
                    :aria-labelledby="CURRENCY_LABEL_ID"
                    :pt="currencyPassThrough"
                    :options="currencyOptions"
                    option-label="label"
                    option-value="value"
                    :invalid="Boolean(fieldErrors.currency)"
                    :loading="isCurrencyListLoadingVisible"
                    filter
                    :filter-fields="SEARCH_FIELDS"
                    filter-placeholder="Поиск валюты"
                    fluid
                />
            </FormField>

            <Message v-if="!isEditing && isCurrencyListFailed" severity="warn" :closable="false">
                <div class="inline-notice">
                    <span>{{ CURRENCY_LIST_FAILED_TEXT }}</span>
                    <Button
                        label="Повторить"
                        size="small"
                        severity="secondary"
                        outlined
                        :loading="isCurrencyRetryRunning"
                        :aria-busy="isCurrencyRetryRunning"
                        @click="retryCurrencyList"
                    />
                </div>
            </Message>

            <p v-if="isEditing" class="dialog-form__fact">{{ fixedFacts }}</p>

            <FormField
                :label="balanceLabel"
                :input-id="BALANCE_INPUT_ID"
                :error="fieldErrors.initial_balance"
                :hint="BALANCE_HINT"
                is-required
            >
                <InputText
                    :id="BALANCE_INPUT_ID"
                    v-model="form.initialBalance"
                    v-bind="balanceDescription"
                    class="money"
                    inputmode="decimal"
                    autocomplete="off"
                    :invalid="Boolean(fieldErrors.initial_balance)"
                    fluid
                />
            </FormField>

            <div v-if="isEditing" class="dialog-form__checkbox">
                <Checkbox v-model="form.isArchived" :input-id="ARCHIVE_INPUT_ID" binary />
                <label :for="ARCHIVE_INPUT_ID">{{ ARCHIVE_LABEL }}</label>
            </div>

            <Message v-if="formError" severity="error" :closable="false">{{ formError }}</Message>

            <div class="dialog-form__actions">
                <Button
                    type="submit"
                    label="Сохранить"
                    :aria-label="saveAriaLabel"
                    :loading="isSavingVisible"
                    :disabled="isSaving"
                    :aria-busy="isSaving"
                />
                <Button type="button" label="Отмена" severity="secondary" outlined :disabled="isSaving" @click="close" />
            </div>
        </form>
    </Dialog>
</template>
