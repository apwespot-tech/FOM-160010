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
import { ApiError, describeError } from "../services/apiClient";
import type { Account, TransferInput } from "../types/ledger";
import { listActiveAccountOptions } from "../utils/accountOptions";
import { isoDateToLocalDate, localDateToIsoDate, readTodayInTimeZone } from "../utils/dates";
import { buildCloseButtonProps } from "../utils/dialogs";
import { buildLabelId } from "../utils/formIds";
import { isZeroAmount, NON_BREAKING_SPACE, normalizeAmountInput } from "../utils/money";

interface TransferForm {
    fromAccountId: number | null;
    toAccountId: number | null;
    amount: string;
    date: Date | null;
    note: string;
}

const NOTE_MAX_LENGTH = 255;
const FROM_INPUT_ID = "transfer-from-account";
const FROM_LABEL_ID = buildLabelId(FROM_INPUT_ID);
const TO_INPUT_ID = "transfer-to-account";
const TO_LABEL_ID = buildLabelId(TO_INPUT_ID);
const AMOUNT_INPUT_ID = "transfer-amount";
const DATE_INPUT_ID = "transfer-date";
const NOTE_INPUT_ID = "transfer-note";
const DATE_HINT = "Не позже сегодняшнего дня";
const NOTE_HINT = "Попадёт в обе операции перевода";
const TRANSFER_FACT = "Общий баланс от перевода не меняется. Изменить перевод нельзя: ошибочный удаляется и записывается заново";
const AMOUNT_FORMAT_TEXT = "Введите сумму числом, например 1250.50";
const AMOUNT_NOT_POSITIVE_TEXT = "Сумма должна быть больше нуля";
const NOTE_TOO_LONG_TEXT = `Заметка не длиннее ${NOTE_MAX_LENGTH}${NON_BREAKING_SPACE}знаков`;
const SHOWN_FIELD_NAMES = ["from_account_id", "to_account_id", "amount_out", "date", "note"];

const props = defineProps<{
    accounts: Account[];
    timeZone: string;
}>();

const isVisible = defineModel<boolean>("visible", { required: true });

const { createMutation } = useTransferMutations();
const { notifySuccess } = useNotifier();
const { clearFieldErrors, describeInput, fieldErrors, hasFieldErrors, placeFieldErrors, setFieldError } = useFieldErrors();

const form = reactive<TransferForm>({
    fromAccountId: null,
    toAccountId: null,
    amount: "",
    date: null,
    note: "",
});

const formError = ref("");
const todayDate = ref<Date | null>(null);

const isSaving = computed(() => createMutation.isPending.value);
const isSavingVisible = useDelayedFlag(isSaving);
const saveLabel = computed(() => (isSavingVisible.value ? "Сохранение…" : "Перевести"));
const closeButtonProps = computed(() => buildCloseButtonProps(isSaving.value));
const maxDate = computed(() => todayDate.value ?? undefined);
const amountDescription = computed(() => describeInput(AMOUNT_INPUT_ID, "amount_out", { isRequired: true }));
const noteDescription = computed(() => describeInput(NOTE_INPUT_ID, "note", { hasHint: true }));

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

function resetForm(): void {
    // Сегодняшний день пересчитывается при каждом открытии: вкладка могла пролежать открытой с вечера
    todayDate.value = isoDateToLocalDate(readTodayInTimeZone(props.timeZone));
    form.fromAccountId = null;
    form.toAccountId = null;
    form.amount = "";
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

function checkAmount(): void {
    const normalizedAmount = normalizeAmountInput(form.amount, true);

    if (normalizedAmount === null) {
        setFieldError("amount_out", AMOUNT_FORMAT_TEXT);

        return;
    }

    // Направление перевода задают счета, а не знак суммы
    const isPositive = !normalizedAmount.startsWith("-") && !isZeroAmount(normalizedAmount);

    setFieldError("amount_out", isPositive ? null : AMOUNT_NOT_POSITIVE_TEXT);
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
    checkDate();
    checkNote();
}

// Значения собираются из уже проверенной формы, поэтому пустых счетов, суммы и даты в них не бывает
function readFormValues(): TransferInput | null {
    const { fromAccountId, toAccountId, date } = form;
    const amountOut = normalizeAmountInput(form.amount);
    const isIncomplete = fromAccountId === null || toAccountId === null || date === null || amountOut === null;

    if (isIncomplete) {
        return null;
    }

    return {
        fromAccountId,
        toAccountId,
        amountOut,
        date: localDateToIsoDate(date),
        note: form.note.trim(),
    };
}

function close(): void {
    isVisible.value = false;
}

function showSaveError(error: unknown): void {
    const serverFieldErrors = error instanceof ApiError ? error.fieldErrors : {};
    const hiddenMessages = placeFieldErrors(serverFieldErrors, SHOWN_FIELD_NAMES);

    if (hiddenMessages.length > 0) {
        formError.value = hiddenMessages.join(". ");

        return;
    }

    if (!hasFieldErrors()) {
        formError.value = describeError(error);
    }
}

async function save(): Promise<void> {
    if (isSaving.value) {
        return;
    }

    formError.value = "";
    checkForm();

    const values = readFormValues();

    if (hasFieldErrors() || values === null) {
        return;
    }

    try {
        await createMutation.mutateAsync(values);
        notifySuccess("Перевод добавлен");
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
        <form class="dialog-form" novalidate @submit.prevent="save">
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

            <FormField label="Сумма, ₽" :input-id="AMOUNT_INPUT_ID" :error="fieldErrors.amount_out" is-required>
                <InputText
                    :id="AMOUNT_INPUT_ID"
                    v-model="form.amount"
                    v-bind="amountDescription"
                    class="money"
                    inputmode="decimal"
                    autocomplete="off"
                    :invalid="Boolean(fieldErrors.amount_out)"
                    fluid
                    @blur="checkAmount"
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
                    @blur="checkNote"
                />
            </FormField>

            <p class="dialog-form__fact">{{ TRANSFER_FACT }}</p>

            <Message v-if="formError" severity="error" :closable="false">{{ formError }}</Message>

            <div class="dialog-form__actions">
                <Button type="submit" :label="saveLabel" :loading="isSavingVisible" :disabled="isSaving" />
                <Button type="button" label="Отмена" severity="secondary" outlined :disabled="isSaving" @click="close" />
            </div>
        </form>
    </Dialog>
</template>
