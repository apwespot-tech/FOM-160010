<script setup lang="ts">
import Button from "primevue/button";
import DatePicker from "primevue/datepicker";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import { computed, reactive, ref, watch } from "vue";

import FormField from "./FormField.vue";
import { useDelayedFlag } from "../composables/useDelayedFlag";
import { useFieldErrors } from "../composables/useFieldErrors";
import { useNotifier } from "../composables/useNotifier";
import { useTransferMutations } from "../composables/useTransfers";
import { ApiError, describeError, LOST_RESPONSE_DIALOG_HINT } from "../services/apiClient";
import type { Account, TransferInput } from "../types/ledger";
import { listActiveAccountOptions } from "../utils/accountOptions";
import { readBusyAriaLabel } from "../utils/buttons";
import { buildAmountLabel, describeExchangeDifference } from "../utils/currencies";
import { isoDateToLocalDate, localDateToIsoDate, readTodayInTimeZone } from "../utils/dates";
import { buildCloseButtonProps } from "../utils/dialogs";
import { buildLabelId } from "../utils/formIds";
import { isZeroAmount, NON_BREAKING_SPACE, normalizeAmountInput } from "../utils/money";

interface TransferForm {
    fromAccountId: number | null;
    toAccountId: number | null;
    amount: string;
    amountIn: string;
    date: Date | null;
    note: string;
}

const NOTE_MAX_LENGTH = 255;
const FORM_ID = "transfer-form";
const FROM_INPUT_ID = "transfer-from-account";
const FROM_LABEL_ID = buildLabelId(FROM_INPUT_ID);
const TO_INPUT_ID = "transfer-to-account";
const TO_LABEL_ID = buildLabelId(TO_INPUT_ID);
const AMOUNT_INPUT_ID = "transfer-amount";
const AMOUNT_IN_INPUT_ID = "transfer-amount-in";
const DATE_INPUT_ID = "transfer-date";
const NOTE_INPUT_ID = "transfer-note";
const DATE_HINT = "Не позже сегодняшнего дня";
const NOTE_HINT = "Попадёт в обе операции перевода";
const TRANSFER_BALANCE_FACT = "Общий баланс от перевода не меняется";
// Между валютами зачисленную сумму назначает банк, поэтому её вводят вручную, а разницу с курсом Банка России считает сервер
const CROSS_CURRENCY_FACT = "Отклонение от курса Банка России станет курсовой разницей: сводка покажет её отдельно от доходов и расходов";
const TRANSFER_EDIT_FACT = "Изменить перевод нельзя: ошибочный удаляется и записывается заново";
const AMOUNT_IN_HINT = "Сколько пришло на счёт зачисления по курсу банка";
const AMOUNT_FORMAT_TEXT = "Введите сумму числом, например 1250.50";
const AMOUNT_NOT_POSITIVE_TEXT = "Сумма должна быть больше нуля";
const NOTE_TOO_LONG_TEXT = `Заметка не длиннее ${NOTE_MAX_LENGTH}${NON_BREAKING_SPACE}знаков`;
const SHOWN_FIELD_NAMES = ["from_account_id", "to_account_id", "amount_out", "date", "note"];
// Поле зачисления видно только при переводе между валютами: иначе его ошибка ушла бы под скрытое поле
const CROSS_CURRENCY_FIELD_NAMES = [...SHOWN_FIELD_NAMES, "amount_in"];

const props = defineProps<{
    accounts: Account[];
    timeZone: string;
}>();

const isVisible = defineModel<boolean>("visible", { required: true });

const { createMutation } = useTransferMutations();
const { notifySuccess } = useNotifier();
const {
    clearErrorsOnChange,
    clearFieldErrors,
    describeInput,
    fieldErrors,
    focusFirstInvalidField,
    hasFieldErrors,
    placeFieldErrors,
    setFieldError,
} = useFieldErrors();

const form = reactive<TransferForm>({
    fromAccountId: null,
    toAccountId: null,
    amount: "",
    amountIn: "",
    date: null,
    note: "",
});

clearErrorsOnChange({
    from_account_id: () => form.fromAccountId,
    to_account_id: () => form.toAccountId,
    amount_out: () => form.amount,
    amount_in: () => form.amountIn,
    date: () => form.date,
    note: () => form.note,
});

const formError = ref("");
const todayDate = ref<Date | null>(null);

const isSaving = computed(() => createMutation.isPending.value);
const isSavingVisible = useDelayedFlag(isSaving);
const saveAriaLabel = computed(() => readBusyAriaLabel(isSavingVisible.value, "Перевод…"));
const closeButtonProps = computed(() => buildCloseButtonProps(isSaving.value));
const maxDate = computed(() => todayDate.value ?? undefined);
const amountDescription = computed(() => describeInput(AMOUNT_INPUT_ID, "amount_out", { isRequired: true }));
const noteDescription = computed(() => describeInput(NOTE_INPUT_ID, "note", { hasHint: true }));
const amountInDescription = computed(() => describeInput(AMOUNT_IN_INPUT_ID, "amount_in", { hasHint: true, isRequired: true }));
const accountsById = computed(() => new Map(props.accounts.map((account) => [account.id, account])));
const fromCurrency = computed(() => readAccountCurrency(form.fromAccountId));
const toCurrency = computed(() => readAccountCurrency(form.toAccountId));
const isCrossCurrency = computed(() => form.fromAccountId !== null && form.toAccountId !== null && fromCurrency.value !== toCurrency.value);
const amountTitle = computed(() => (isCrossCurrency.value ? "Списано" : "Сумма"));
const amountLabel = computed(() => buildAmountLabel(fromCurrency.value, amountTitle.value));
const amountInLabel = computed(() => buildAmountLabel(toCurrency.value, "Зачислено"));
const shownFieldNames = computed(() => (isCrossCurrency.value ? CROSS_CURRENCY_FIELD_NAMES : SHOWN_FIELD_NAMES));
const balanceFact = computed(() => (isCrossCurrency.value ? CROSS_CURRENCY_FACT : TRANSFER_BALANCE_FACT));
const transferFact = computed(() => `${balanceFact.value}. ${TRANSFER_EDIT_FACT}`);

// Счёт, выбранный в одном поле, в другом не предлагается: перевод на тот же счёт сервер всё равно отклонит
const fromAccountOptions = computed(() => listActiveAccountOptions(props.accounts, form.toAccountId));
const toAccountOptions = computed(() => listActiveAccountOptions(props.accounts, form.fromAccountId));

// Поля выбора и календарь PrimeVue передают связи с подсказкой и ошибкой своему фокусируемому элементу через pass-through.
// Первое поле диалога получает фокус при открытии, иначе он попал бы на крестик закрытия
const fromPassThrough = computed(() => ({
    label: { ...describeInput(FROM_INPUT_ID, "from_account_id", { isRequired: true }), autofocus: true },
}));

const toPassThrough = computed(() => ({ label: describeInput(TO_INPUT_ID, "to_account_id", { isRequired: true }) }));
const datePassThrough = computed(() => ({ pcInputText: { root: describeInput(DATE_INPUT_ID, "date", { hasHint: true, isRequired: true }) } }));

function readAccountCurrency(accountId: number | null): string | null {
    if (accountId === null) {
        return null;
    }

    return accountsById.value.get(accountId)?.currency ?? null;
}

function resetForm(): void {
    // Сегодняшний день пересчитывается при каждом открытии: вкладка могла пролежать открытой с вечера
    todayDate.value = isoDateToLocalDate(readTodayInTimeZone(props.timeZone));
    form.fromAccountId = null;
    form.toAccountId = null;
    form.amount = "";
    form.amountIn = "";
    form.date = todayDate.value;
    form.note = "";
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

function checkFromAccount(): void {
    setFieldError("from_account_id", form.fromAccountId === null ? "Выберите счёт списания" : null);
}

function checkToAccount(): void {
    setFieldError("to_account_id", form.toAccountId === null ? "Выберите счёт зачисления" : null);
}

function describeAmountError(amountText: string): string | null {
    const normalizedAmount = normalizeAmountInput(amountText, true);

    if (normalizedAmount === null) {
        return AMOUNT_FORMAT_TEXT;
    }

    // Направление перевода задают счета, а не знак суммы
    const isPositive = !normalizedAmount.startsWith("-") && !isZeroAmount(normalizedAmount);

    return isPositive ? null : AMOUNT_NOT_POSITIVE_TEXT;
}

function checkAmount(): void {
    setFieldError("amount_out", describeAmountError(form.amount));
}

function checkAmountIn(): void {
    setFieldError("amount_in", isCrossCurrency.value ? describeAmountError(form.amountIn) : null);
}

function checkDate(): void {
    setFieldError("date", form.date === null ? "Выберите дату" : null);
}

function checkNote(): void {
    const isTooLong = form.note.trim().length > NOTE_MAX_LENGTH;

    setFieldError("note", isTooLong ? NOTE_TOO_LONG_TEXT : null);
}

function checkForm(): void {
    checkFromAccount();
    checkToAccount();
    checkAmount();
    checkAmountIn();
    checkDate();
    checkNote();
}

// Значения собираются из уже проверенной формы, поэтому пустых счетов, суммы и даты в них не бывает
function readFormValues(): TransferInput | null {
    const { fromAccountId, toAccountId, date } = form;
    const amountOut = normalizeAmountInput(form.amount);
    const amountIn = isCrossCurrency.value ? normalizeAmountInput(form.amountIn) : null;
    const isAmountInMissing = isCrossCurrency.value && amountIn === null;
    const isIncomplete = fromAccountId === null || toAccountId === null || date === null || amountOut === null || isAmountInMissing;

    if (isIncomplete) {
        return null;
    }

    return {
        fromAccountId,
        toAccountId,
        amountOut,
        amountIn,
        date: localDateToIsoDate(date),
        note: form.note.trim(),
    };
}

function close(): void {
    isVisible.value = false;
}

function showSaveError(error: unknown): void {
    const serverFieldErrors = error instanceof ApiError ? error.fieldErrors : {};
    const hiddenMessages = placeFieldErrors(serverFieldErrors, shownFieldNames.value);

    void focusFirstInvalidField(FORM_ID);

    if (hiddenMessages.length > 0) {
        formError.value = hiddenMessages.join(". ");

        return;
    }

    if (!hasFieldErrors()) {
        formError.value = describeError(error, LOST_RESPONSE_DIALOG_HINT);
    }
}

function describeCreatedTransfer(exchangeDifference: string): string {
    const difference = describeExchangeDifference(exchangeDifference);

    if (difference === null) {
        return "Перевод добавлен";
    }

    return `Перевод добавлен. Курсовая разница: ${difference.label} ${difference.amountText}`;
}

async function save(): Promise<void> {
    if (isSaving.value) {
        return;
    }

    formError.value = "";
    checkForm();

    const values = readFormValues();

    if (hasFieldErrors() || values === null) {
        void focusFirstInvalidField(FORM_ID);

        return;
    }

    try {
        const transfer = await createMutation.mutateAsync(values);
        notifySuccess(describeCreatedTransfer(transfer.exchangeDifference));
        close();
    } catch (error) {
        showSaveError(error);
    }
}
</script>

<template>
    <Dialog
        v-model:visible="isVisible"
        header="Новый перевод"
        modal
        :draggable="false"
        :close-on-escape="!isSaving"
        :close-button-props="closeButtonProps"
    >
        <form :id="FORM_ID" class="dialog-form" novalidate @submit.prevent="save">
            <FormField label="Откуда" :input-id="FROM_INPUT_ID" :error="fieldErrors.from_account_id" is-required>
                <Select
                    v-model="form.fromAccountId"
                    :input-id="FROM_INPUT_ID"
                    :aria-labelledby="FROM_LABEL_ID"
                    :pt="fromPassThrough"
                    :options="fromAccountOptions"
                    option-label="label"
                    option-value="value"
                    placeholder="Выберите счёт списания"
                    :invalid="Boolean(fieldErrors.from_account_id)"
                    fluid
                    @change="checkFromAccount"
                />
            </FormField>

            <FormField label="Куда" :input-id="TO_INPUT_ID" :error="fieldErrors.to_account_id" is-required>
                <Select
                    v-model="form.toAccountId"
                    :input-id="TO_INPUT_ID"
                    :aria-labelledby="TO_LABEL_ID"
                    :pt="toPassThrough"
                    :options="toAccountOptions"
                    option-label="label"
                    option-value="value"
                    placeholder="Выберите счёт зачисления"
                    :invalid="Boolean(fieldErrors.to_account_id)"
                    fluid
                    @change="checkToAccount"
                />
            </FormField>

            <FormField :label="amountLabel" :input-id="AMOUNT_INPUT_ID" :error="fieldErrors.amount_out" is-required>
                <InputText
                    :id="AMOUNT_INPUT_ID"
                    v-model="form.amount"
                    v-bind="amountDescription"
                    class="money"
                    inputmode="decimal"
                    autocomplete="off"
                    :invalid="Boolean(fieldErrors.amount_out)"
                    fluid
                />
            </FormField>

            <FormField
                v-if="isCrossCurrency"
                :label="amountInLabel"
                :input-id="AMOUNT_IN_INPUT_ID"
                :error="fieldErrors.amount_in"
                :hint="AMOUNT_IN_HINT"
                is-required
            >
                <InputText
                    :id="AMOUNT_IN_INPUT_ID"
                    v-model="form.amountIn"
                    v-bind="amountInDescription"
                    class="money"
                    inputmode="decimal"
                    autocomplete="off"
                    :invalid="Boolean(fieldErrors.amount_in)"
                    fluid
                />
            </FormField>

            <FormField label="Дата" :input-id="DATE_INPUT_ID" :error="fieldErrors.date" :hint="DATE_HINT" is-required>
                <DatePicker
                    v-model="form.date"
                    :input-id="DATE_INPUT_ID"
                    :pt="datePassThrough"
                    date-format="yy-mm-dd"
                    :max-date="maxDate"
                    :invalid="Boolean(fieldErrors.date)"
                    show-icon
                    fluid
                    @date-select="checkDate"
                />
            </FormField>

            <FormField label="Заметка" :input-id="NOTE_INPUT_ID" :error="fieldErrors.note" :hint="NOTE_HINT">
                <InputText
                    :id="NOTE_INPUT_ID"
                    v-model="form.note"
                    v-bind="noteDescription"
                    :maxlength="NOTE_MAX_LENGTH"
                    :invalid="Boolean(fieldErrors.note)"
                    fluid
                />
            </FormField>

            <p class="dialog-form__fact">{{ transferFact }}</p>

            <Message v-if="formError" severity="error" :closable="false">{{ formError }}</Message>

            <div class="dialog-form__actions">
                <Button
                    type="submit"
                    label="Перевести"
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
