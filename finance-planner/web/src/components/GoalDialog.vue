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
import { useGoalMutations } from "../composables/useGoals";
import { useNotifier } from "../composables/useNotifier";
import { ApiError, describeError, LOST_RESPONSE_DIALOG_HINT } from "../services/apiClient";
import type { Account } from "../types/ledger";
import type { Goal, GoalValues } from "../types/planning";
import { describeAccountWithBalance } from "../utils/accountOptions";
import { readBusyAriaLabel } from "../utils/buttons";
import { RUBLE_CURRENCY } from "../utils/currencies";
import { isoDateToLocalDate, localDateToIsoDate } from "../utils/dates";
import { buildCloseButtonProps } from "../utils/dialogs";
import { checkRequired } from "../utils/formChecks";
import { buildLabelId } from "../utils/formIds";
import { isZeroAmount, NON_BREAKING_SPACE, normalizeAmountInput } from "../utils/money";
import { collectGoalChanges } from "../utils/planningChanges";

interface GoalForm {
    name: string;
    targetAmount: string;
    deadline: Date | null;
    accountChoice: number;
    savedAmount: string;
}

const NAME_MAX_LENGTH = 100;
// Выбор PrimeVue не показывает подпись у варианта со значением null, поэтому «без счёта» записан нулём: id счёта не бывает нулём
const NO_ACCOUNT = 0;
const DEFAULT_SAVED_AMOUNT = "0.00";
const FORM_ID = "goal-form";
const NAME_INPUT_ID = "goal-name";
const TARGET_INPUT_ID = "goal-target";
const DEADLINE_INPUT_ID = "goal-deadline";
const ACCOUNT_INPUT_ID = "goal-account";
const ACCOUNT_LABEL_ID = buildLabelId(ACCOUNT_INPUT_ID);
const SAVED_INPUT_ID = "goal-saved";
const ACCOUNT_HINT = "Прогресс считается от баланса рублёвого накопительного счёта. К счёту привязывается одна цель";
const SAVED_HINT = "Сколько уже отложено. Эту сумму вы меняете сами";
const NAME_TOO_LONG_TEXT = `Название не длиннее ${NAME_MAX_LENGTH}${NON_BREAKING_SPACE}знаков`;
const AMOUNT_FORMAT_TEXT = `Введите сумму числом, например 120${NON_BREAKING_SPACE}000`;
const NO_ACCOUNT_LABEL = "Без счёта, накопленное вводится вручную";
const ACCOUNT_FIELD_NAMES = ["name", "target_amount", "deadline", "account_id"];
const MANUAL_FIELD_NAMES = [...ACCOUNT_FIELD_NAMES, "saved_amount"];
const AMOUNT_NOT_POSITIVE_TEXT = "Сумма должна быть больше нуля";
const SAVED_NEGATIVE_TEXT = "Сумма не может быть меньше нуля";

const props = defineProps<{
    goal: Goal | null;
    accounts: Account[];
    takenAccountIds: ReadonlySet<number>;
}>();

const isVisible = defineModel<boolean>("visible", { required: true });

const { createMutation, updateMutation } = useGoalMutations();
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

const form = reactive<GoalForm>({
    name: "",
    targetAmount: "",
    deadline: null,
    accountChoice: NO_ACCOUNT,
    savedAmount: DEFAULT_SAVED_AMOUNT,
});

clearErrorsOnChange({
    name: () => form.name,
    target_amount: () => form.targetAmount,
    deadline: () => form.deadline,
    account_id: () => form.accountChoice,
    saved_amount: () => form.savedAmount,
});

const formError = ref("");

const isEditing = computed(() => props.goal !== null);
const header = computed(() => (isEditing.value ? "Изменить цель" : "Новая цель"));
const isSaving = computed(() => createMutation.isPending.value || updateMutation.isPending.value);
const isSavingVisible = useDelayedFlag(isSaving);
const saveAriaLabel = computed(() => readBusyAriaLabel(isSavingVisible.value, "Сохранение…"));
const closeButtonProps = computed(() => buildCloseButtonProps(isSaving.value));
const isManual = computed(() => form.accountChoice === NO_ACCOUNT);
const nameDescription = computed(() => describeInput(NAME_INPUT_ID, "name", { isRequired: true }));
const targetDescription = computed(() => describeInput(TARGET_INPUT_ID, "target_amount", { isRequired: true }));
const savedDescription = computed(() => describeInput(SAVED_INPUT_ID, "saved_amount", { hasHint: true, isRequired: true }));
const accountPassThrough = computed(() => ({ label: describeInput(ACCOUNT_INPUT_ID, "account_id", { hasHint: true }) }));
const deadlinePassThrough = computed(() => ({ pcInputText: { root: describeInput(DEADLINE_INPUT_ID, "deadline", { isRequired: true }) } }));

// Привязанный счёт мог уйти в архив после создания цели: он остаётся в списке с той же пометкой, что в других диалогах
function describeGoalAccount(account: Account): string {
    const description = describeAccountWithBalance(account);

    if (account.isArchived) {
        return `${description} (в архиве)`;
    }

    return description;
}

// Подходят свои рублёвые накопительные счета вне архива, к которым не привязана другая цель. Уже привязанный счёт остаётся в списке
const accountOptions = computed(() => {
    const currentAccountId = props.goal?.accountId ?? null;

    const suitableAccounts = props.accounts.filter((account) => {
        const isCurrent = account.id === currentAccountId;
        const isFree = !account.isArchived && !props.takenAccountIds.has(account.id);
        const isSavingsInRubles = account.kind === "savings" && account.currency === RUBLE_CURRENCY;

        return isCurrent || (isFree && isSavingsInRubles);
    });

    const accountChoices = suitableAccounts.map((account) => ({ value: account.id, label: describeGoalAccount(account) }));

    return [{ value: NO_ACCOUNT, label: NO_ACCOUNT_LABEL }, ...accountChoices];
});

function resetForm(): void {
    const goal = props.goal;

    form.name = goal?.name ?? "";
    form.targetAmount = goal?.targetAmount ?? "";
    form.deadline = goal === null ? null : isoDateToLocalDate(goal.deadline);
    form.accountChoice = goal?.accountId ?? NO_ACCOUNT;
    form.savedAmount = goal?.savedAmount ?? DEFAULT_SAVED_AMOUNT;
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

function checkTarget(): void {
    const normalizedAmount = normalizeAmountInput(form.targetAmount, true);

    if (normalizedAmount === null) {
        setFieldError("target_amount", AMOUNT_FORMAT_TEXT);

        return;
    }

    const isPositive = !normalizedAmount.startsWith("-") && !isZeroAmount(normalizedAmount);

    setFieldError("target_amount", isPositive ? null : AMOUNT_NOT_POSITIVE_TEXT);
}

function checkDeadline(): void {
    setFieldError("deadline", form.deadline === null ? "Выберите срок" : null);
}

function checkSaved(): void {
    if (!isManual.value) {
        setFieldError("saved_amount", null);

        return;
    }

    const normalizedAmount = normalizeAmountInput(form.savedAmount, true);

    if (normalizedAmount === null) {
        setFieldError("saved_amount", AMOUNT_FORMAT_TEXT);

        return;
    }

    setFieldError("saved_amount", normalizedAmount.startsWith("-") ? SAVED_NEGATIVE_TEXT : null);
}

function checkForm(): void {
    checkName();
    checkTarget();
    checkDeadline();
    checkSaved();
}

// Сумма вручную у цели со счётом не учитывается, поэтому при выборе счёта остаётся прежней и в запрос не попадает
function readFormValues(): GoalValues | null {
    const { deadline } = form;
    const targetAmount = normalizeAmountInput(form.targetAmount);
    const savedAmount = isManual.value ? normalizeAmountInput(form.savedAmount) : (props.goal?.savedAmount ?? DEFAULT_SAVED_AMOUNT);
    const isIncomplete = targetAmount === null || savedAmount === null || deadline === null;

    if (isIncomplete) {
        return null;
    }

    return {
        name: form.name.trim(),
        targetAmount,
        deadline: localDateToIsoDate(deadline),
        accountId: isManual.value ? null : form.accountChoice,
        savedAmount,
    };
}

function close(): void {
    isVisible.value = false;
}

function showSaveError(error: unknown): void {
    const shownFieldNames = isManual.value ? MANUAL_FIELD_NAMES : ACCOUNT_FIELD_NAMES;
    const serverFieldErrors = error instanceof ApiError ? error.fieldErrors : {};
    const hiddenMessages = placeFieldErrors(serverFieldErrors, shownFieldNames);

    void focusFirstInvalidField(FORM_ID);

    if (hiddenMessages.length > 0) {
        formError.value = hiddenMessages.join(". ");

        return;
    }

    if (!hasFieldErrors()) {
        formError.value = describeError(error, LOST_RESPONSE_DIALOG_HINT);
    }
}

async function saveGoal(values: GoalValues): Promise<void> {
    const goal = props.goal;

    if (goal === null) {
        await createMutation.mutateAsync(values);
        notifySuccess("Цель добавлена");

        return;
    }

    const changes = collectGoalChanges(goal, values);

    // Без изменений запрос не нужен, диалог просто закрывается
    if (Object.keys(changes).length === 0) {
        return;
    }

    await updateMutation.mutateAsync({ goalId: goal.id, changes });
    notifySuccess("Цель сохранена");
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
        await saveGoal(values);
        close();
    } catch (error) {
        showSaveError(error);
    }
}
</script>

<template>
    <Dialog v-model:visible="isVisible" :header="header" modal :draggable="false" :close-on-escape="!isSaving" :close-button-props="closeButtonProps">
        <form :id="FORM_ID" class="dialog-form" novalidate @submit.prevent="save">
            <FormField label="Название" :input-id="NAME_INPUT_ID" :error="fieldErrors.name" is-required>
                <InputText
                    :id="NAME_INPUT_ID"
                    v-model="form.name"
                    v-bind="nameDescription"
                    :maxlength="NAME_MAX_LENGTH"
                    :invalid="Boolean(fieldErrors.name)"
                    autofocus
                    fluid
                />
            </FormField>

            <FormField label="Целевая сумма, ₽" :input-id="TARGET_INPUT_ID" :error="fieldErrors.target_amount" is-required>
                <InputText
                    :id="TARGET_INPUT_ID"
                    v-model="form.targetAmount"
                    v-bind="targetDescription"
                    class="money"
                    inputmode="decimal"
                    autocomplete="off"
                    :invalid="Boolean(fieldErrors.target_amount)"
                    fluid
                />
            </FormField>

            <FormField label="Срок" :input-id="DEADLINE_INPUT_ID" :error="fieldErrors.deadline" is-required>
                <DatePicker
                    v-model="form.deadline"
                    :input-id="DEADLINE_INPUT_ID"
                    :pt="deadlinePassThrough"
                    date-format="yy-mm-dd"
                    :invalid="Boolean(fieldErrors.deadline)"
                    show-icon
                    fluid
                    @date-select="checkDeadline"
                />
            </FormField>

            <FormField label="Счёт цели" :input-id="ACCOUNT_INPUT_ID" :error="fieldErrors.account_id" :hint="ACCOUNT_HINT">
                <Select
                    v-model="form.accountChoice"
                    :input-id="ACCOUNT_INPUT_ID"
                    :aria-labelledby="ACCOUNT_LABEL_ID"
                    :pt="accountPassThrough"
                    :options="accountOptions"
                    option-label="label"
                    option-value="value"
                    :invalid="Boolean(fieldErrors.account_id)"
                    fluid
                    @change="checkSaved"
                />
            </FormField>

            <FormField
                v-if="isManual"
                label="Накоплено, ₽"
                :input-id="SAVED_INPUT_ID"
                :error="fieldErrors.saved_amount"
                :hint="SAVED_HINT"
                is-required
            >
                <InputText
                    :id="SAVED_INPUT_ID"
                    v-model="form.savedAmount"
                    v-bind="savedDescription"
                    class="money"
                    inputmode="decimal"
                    autocomplete="off"
                    :invalid="Boolean(fieldErrors.saved_amount)"
                    fluid
                />
            </FormField>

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
