<script setup lang="ts">
import Button from "primevue/button";
import DatePicker from "primevue/datepicker";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import SelectButton from "primevue/selectbutton";
import { computed, reactive, ref, watch } from "vue";

import FormField from "./FormField.vue";
import { useDelayedFlag } from "../composables/useDelayedFlag";
import { useFieldErrors } from "../composables/useFieldErrors";
import { useNotifier } from "../composables/useNotifier";
import { useRuleMutations } from "../composables/useRules";
import { ApiError, describeError, LOST_RESPONSE_DIALOG_HINT } from "../services/apiClient";
import type { Account, Category, CategoryKind } from "../types/ledger";
import type { RecurringRule, RecurringRuleValues, RuleFrequency } from "../types/recurring";
import { describeAccountChoice } from "../utils/accountOptions";
import { readBusyAriaLabel } from "../utils/buttons";
import { buildCategoryOption } from "../utils/categoryOptions";
import type { CategoryOption } from "../utils/categoryOptions";
import { buildAmountLabel } from "../utils/currencies";
import { isoDateToLocalDate, localDateToIsoDate, readTodayInTimeZone } from "../utils/dates";
import { buildCloseButtonProps } from "../utils/dialogs";
import { checkRequired } from "../utils/formChecks";
import { buildLabelId } from "../utils/formIds";
import { CATEGORY_KIND_LABELS, CATEGORY_KIND_OPTIONS } from "../utils/ledgerLabels";
import { isZeroAmount, NON_BREAKING_SPACE, normalizeAmountInput } from "../utils/money";
import { collectRuleChanges, describeSchedule, listDayOptions, RULE_FREQUENCY_OPTIONS } from "../utils/ruleLabels";
import { isTodayFirstPlanDate, readIsoWeekDay } from "../utils/ruleSchedule";
import { SEARCH_FIELDS } from "../utils/search";

interface RuleForm {
    name: string;
    kind: CategoryKind;
    accountId: number | null;
    categoryId: number | null;
    amount: string;
    frequency: RuleFrequency;
    day: number;
    startDate: Date | null;
    endDate: Date | null;
}

interface SelectOption {
    value: number;
    label: string;
}

const NAME_MAX_LENGTH = 100;
const DEFAULT_KIND: CategoryKind = "expense";
const DEFAULT_FREQUENCY: RuleFrequency = "monthly";
const DEFAULT_DAY = 1;
const FORM_ID = "rule-form";
const NAME_INPUT_ID = "rule-name";
const KIND_LABEL_ID = "rule-kind-label";
const ACCOUNT_INPUT_ID = "rule-account";
const ACCOUNT_LABEL_ID = buildLabelId(ACCOUNT_INPUT_ID);
const CATEGORY_INPUT_ID = "rule-category";
const CATEGORY_LABEL_ID = buildLabelId(CATEGORY_INPUT_ID);
const AMOUNT_INPUT_ID = "rule-amount";
const FREQUENCY_LABEL_ID = "rule-frequency-label";
const DAY_INPUT_ID = "rule-day";
const DAY_LABEL_ID = buildLabelId(DAY_INPUT_ID);
const START_INPUT_ID = "rule-start";
const END_INPUT_ID = "rule-end";
const NAME_HINT = "Попадёт в заметку каждой операции правила";
const MONTH_DAY_HINT = "Если в месяце меньше дней, операция появится в последний день месяца";
const START_HINT = "За прошедшие дни правило не начисляет: первая операция будет не раньше сегодняшнего дня";
const END_HINT = "Можно оставить пустым, тогда правило бессрочное";
const NAME_TOO_LONG_TEXT = `Название не длиннее ${NAME_MAX_LENGTH}${NON_BREAKING_SPACE}знаков`;
const AMOUNT_FORMAT_TEXT = `Введите сумму числом, например 35${NON_BREAKING_SPACE}000`;
const TODAY_PLAN_DATE_TEXT = "Сегодня день расписания, поэтому операция за сегодня запишется сразу при сохранении";
// Сервер не знает, внесён ли уже этот платёж вручную, поэтому подсказка предлагает начать правило со следующего периода
const NEXT_PERIOD_ADVICE: Record<RuleFrequency, string> = {
    monthly: "Если операция за этот месяц уже записана вручную, начните правило со следующего месяца",
    weekly: "Если операция за эту неделю уже записана вручную, начните правило со следующей недели",
};
// Сообщение меняется вместе с полями формы, поэтому диктор читает его в паузе, а не перебивает объявление диалога
const POLITE_NOTICE_PASS_THROUGH = { root: { role: "status", "aria-live": "polite" } };
const NEXT_DAY_OFFSET = 1;
// Поля, которые форма показывает: ошибку другого поля сервер вернёт текстом над кнопками
const SHOWN_FIELD_NAMES = ["name", "account_id", "category_id", "amount", "day", "start_date", "end_date"];
const AMOUNT_NOT_POSITIVE_TEXT = "Сумма должна быть больше нуля";
const END_BEFORE_START_TEXT = "Конец срока не может быть раньше начала";

const props = defineProps<{
    rule: RecurringRule | null;
    accounts: Account[];
    categories: Category[];
    timeZone: string;
}>();

const isVisible = defineModel<boolean>("visible", { required: true });

const { createMutation, updateMutation } = useRuleMutations();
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

const form = reactive<RuleForm>({
    name: "",
    kind: DEFAULT_KIND,
    accountId: null,
    categoryId: null,
    amount: "",
    frequency: DEFAULT_FREQUENCY,
    day: DEFAULT_DAY,
    startDate: null,
    endDate: null,
});

clearErrorsOnChange({
    name: () => form.name,
    account_id: () => form.accountId,
    category_id: () => form.categoryId,
    amount: () => form.amount,
    day: () => form.day,
    start_date: () => form.startDate,
    end_date: () => form.endDate,
});

const formError = ref("");

const isEditing = computed(() => props.rule !== null);
const header = computed(() => (isEditing.value ? "Изменить правило" : "Новое правило"));
const isSaving = computed(() => createMutation.isPending.value || updateMutation.isPending.value);
const isSavingVisible = useDelayedFlag(isSaving);
const saveAriaLabel = computed(() => readBusyAriaLabel(isSavingVisible.value, "Сохранение…"));
const closeButtonProps = computed(() => buildCloseButtonProps(isSaving.value));
const dayOptions = computed(() => listDayOptions(form.frequency));
const dayLabel = computed(() => (form.frequency === "monthly" ? "День месяца" : "День недели"));
const dayHint = computed(() => (form.frequency === "monthly" ? MONTH_DAY_HINT : undefined));
const minEndDate = computed(() => readStartDate() ?? undefined);
const nameDescription = computed(() => describeInput(NAME_INPUT_ID, "name", { hasHint: true, isRequired: true }));
const amountDescription = computed(() => describeInput(AMOUNT_INPUT_ID, "amount", { isRequired: true }));
const amountLabel = computed(() => buildAmountLabel(readSelectedCurrency()));
const accountPassThrough = computed(() => ({ label: describeInput(ACCOUNT_INPUT_ID, "account_id", { isRequired: true }) }));
const categoryPassThrough = computed(() => ({ label: describeInput(CATEGORY_INPUT_ID, "category_id", { isRequired: true }) }));
const dayPassThrough = computed(() => ({ label: describeInput(DAY_INPUT_ID, "day", { hasHint: dayHint.value !== undefined, isRequired: true }) }));
const startPassThrough = computed(() => {
    const startDescription = describeInput(START_INPUT_ID, "start_date", { hasHint: true, isRequired: true });

    return { pcInputText: { root: startDescription } };
});

const endPassThrough = computed(() => ({ pcInputText: { root: describeInput(END_INPUT_ID, "end_date", { hasHint: true }) } }));

// Сегодняшняя плановая дата применяется в том же запросе, что создаёт правило, и диалог предупреждает об этом заранее
const willApplyToday = computed(() => {
    const today = readToday();

    if (isEditing.value || form.startDate === null || today === null) {
        return false;
    }

    return isTodayFirstPlanDate(form.frequency, form.day, form.startDate, form.endDate, today);
});

const todayPlanDateText = computed(() => `${TODAY_PLAN_DATE_TEXT}. ${NEXT_PERIOD_ADVICE[form.frequency]}`);

// Расписание и вид после создания не меняются: при правке они показаны справкой
const scheduleFact = computed(() => {
    const rule = props.rule;

    if (rule === null) {
        return "";
    }

    const kindLabel = CATEGORY_KIND_LABELS[rule.kind];
    const schedule = describeSchedule(rule.frequency, rule.day);

    return `${kindLabel}. ${schedule}, начало ${rule.startDate}. Расписание не меняется: для другого дня создайте новое правило`;
});

// Новым счётом становится только действующий счёт той же валюты, а уже выбранный архивный счёт остаётся в списке
const accountOptions = computed<SelectOption[]>(() => {
    const rule = props.rule;
    const currentAccount = rule === null ? undefined : props.accounts.find((account) => account.id === rule.accountId);

    const suitableAccounts = props.accounts.filter((account) => {
        const isCurrent = account.id === rule?.accountId;
        const hasSameCurrency = currentAccount === undefined || account.currency === currentAccount.currency;

        return isCurrent || (!account.isArchived && hasSameCurrency);
    });

    return suitableAccounts.map((account) => ({ value: account.id, label: describeAccountChoice(account) }));
});

const categoryOptions = computed<CategoryOption[]>(() => {
    const suitableCategories = props.categories.filter((category) => category.kind === form.kind);

    return suitableCategories.map(buildCategoryOption);
});

// При правке начало берётся из правила: оно не меняется и в форме не показано
function readStartDate(): Date | null {
    const rule = props.rule;

    if (rule === null) {
        return form.startDate;
    }

    return isoDateToLocalDate(rule.startDate);
}

function readToday(): Date | null {
    return isoDateToLocalDate(readTodayInTimeZone(props.timeZone));
}

// Начало по умолчанию завтрашнее: операция за сегодня записывается, только если пользователь сам выберет сегодняшнюю дату.
// Иначе сохранение без правок сразу начисляло бы платёж, который мог быть уже записан вручную
function readTomorrow(): Date | null {
    const today = readToday();

    if (today === null) {
        return null;
    }

    return new Date(today.getFullYear(), today.getMonth(), today.getDate() + NEXT_DAY_OFFSET);
}

// По умолчанию день расписания сегодняшний: число месяца у ежемесячного правила и день недели у еженедельного
function readDefaultDay(frequency: RuleFrequency): number {
    const today = readToday();

    if (today === null) {
        return DEFAULT_DAY;
    }

    return frequency === "monthly" ? today.getDate() : readIsoWeekDay(today);
}

// Сумма правила записывается в валюте счёта, поэтому подпись поля следует за выбранным счётом
function readSelectedCurrency(): string | null {
    const selectedAccount = props.accounts.find((account) => account.id === form.accountId);

    return selectedAccount?.currency ?? null;
}

function chooseDefaultAccountId(): number | null {
    const activeAccounts = props.accounts.filter((account) => !account.isArchived);

    // Единственный счёт подставляется сам, из нескольких пользователь выбирает явно
    if (activeAccounts.length === 1) {
        return activeAccounts[0].id;
    }

    return null;
}

function resetForm(): void {
    const rule = props.rule;
    const endDate = rule?.endDate ?? null;
    const frequency = rule?.frequency ?? DEFAULT_FREQUENCY;

    form.name = rule?.name ?? "";
    form.kind = rule?.kind ?? DEFAULT_KIND;
    form.accountId = rule?.accountId ?? chooseDefaultAccountId();
    form.categoryId = rule?.categoryId ?? null;
    form.amount = rule?.amount ?? "";
    form.frequency = frequency;
    form.day = rule?.day ?? readDefaultDay(frequency);
    form.startDate = rule === null ? readTomorrow() : isoDateToLocalDate(rule.startDate);
    form.endDate = endDate === null ? null : isoDateToLocalDate(endDate);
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

// Категория другого вида к правилу не подходит, поэтому при смене вида выбор сбрасывается
watch(
    () => form.kind,
    () => {
        const isCategorySuitable = categoryOptions.value.some((option) => option.value === form.categoryId);

        if (!isCategorySuitable) {
            form.categoryId = null;
        }
    },
);

// Число месяца и день недели значат разное, поэтому при смене периодичности день снова становится сегодняшним
watch(
    () => form.frequency,
    (frequency) => {
        if (!isEditing.value) {
            form.day = readDefaultDay(frequency);
        }
    },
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

function checkAccount(): void {
    setFieldError("account_id", form.accountId === null ? "Выберите счёт" : null);
}

function checkCategory(): void {
    setFieldError("category_id", form.categoryId === null ? "Выберите категорию" : null);
}

function checkAmount(): void {
    const normalizedAmount = normalizeAmountInput(form.amount, true);

    if (normalizedAmount === null) {
        setFieldError("amount", AMOUNT_FORMAT_TEXT);

        return;
    }

    const isPositive = !normalizedAmount.startsWith("-") && !isZeroAmount(normalizedAmount);

    setFieldError("amount", isPositive ? null : AMOUNT_NOT_POSITIVE_TEXT);
}

function checkStartDate(): void {
    if (!isEditing.value) {
        setFieldError("start_date", form.startDate === null ? "Выберите дату начала" : null);
    }
}

function checkEndDate(): void {
    const startDate = readStartDate();
    const isBeforeStart = form.endDate !== null && startDate !== null && form.endDate < startDate;

    setFieldError("end_date", isBeforeStart ? END_BEFORE_START_TEXT : null);
}

function checkForm(): void {
    checkName();
    checkAccount();
    checkCategory();
    checkAmount();
    checkStartDate();
    checkEndDate();
}

function readEndDate(): string | null {
    return form.endDate === null ? null : localDateToIsoDate(form.endDate);
}

// Значения собираются из уже проверенной формы, поэтому пустых счёта, категории и суммы в них не бывает
function readFormValues(): RecurringRuleValues | null {
    const { accountId, categoryId } = form;
    const amount = normalizeAmountInput(form.amount);
    const isIncomplete = accountId === null || categoryId === null || amount === null;

    if (isIncomplete) {
        return null;
    }

    return { name: form.name.trim(), accountId, categoryId, amount, endDate: readEndDate() };
}

function close(): void {
    isVisible.value = false;
}

function showSaveError(error: unknown): void {
    const serverFieldErrors = error instanceof ApiError ? error.fieldErrors : {};
    const hiddenMessages = placeFieldErrors(serverFieldErrors, SHOWN_FIELD_NAMES);

    void focusFirstInvalidField(FORM_ID);

    if (hiddenMessages.length > 0) {
        formError.value = hiddenMessages.join(". ");

        return;
    }

    if (!hasFieldErrors()) {
        formError.value = describeError(error, LOST_RESPONSE_DIALOG_HINT);
    }
}

async function saveRule(values: RecurringRuleValues): Promise<void> {
    const rule = props.rule;

    if (rule === null) {
        if (form.startDate === null) {
            return;
        }

        const startDate = localDateToIsoDate(form.startDate);
        const isTodayApplied = willApplyToday.value;

        await createMutation.mutateAsync({ ...values, frequency: form.frequency, day: form.day, startDate });
        notifySuccess(isTodayApplied ? "Правило добавлено, операция за сегодня записана" : "Правило добавлено");

        return;
    }

    const changes = collectRuleChanges(rule, values);

    // Без изменений запрос не нужен, диалог просто закрывается
    if (Object.keys(changes).length === 0) {
        return;
    }

    await updateMutation.mutateAsync({ ruleId: rule.id, changes });
    notifySuccess("Правило сохранено");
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
        await saveRule(values);
        close();
    } catch (error) {
        showSaveError(error);
    }
}
</script>

<template>
    <Dialog v-model:visible="isVisible" :header="header" modal :draggable="false" :close-on-escape="!isSaving" :close-button-props="closeButtonProps">
        <form :id="FORM_ID" class="dialog-form" novalidate @submit.prevent="save">
            <FormField label="Название" :input-id="NAME_INPUT_ID" :error="fieldErrors.name" :hint="NAME_HINT" is-required>
                <InputText
                    :id="NAME_INPUT_ID"
                    v-model="form.name"
                    v-bind="nameDescription"
                    :maxlength="NAME_MAX_LENGTH"
                    :invalid="Boolean(fieldErrors.name)"
                    autocomplete="off"
                    autofocus
                    fluid
                />
            </FormField>

            <p v-if="isEditing" class="dialog-form__fact">{{ scheduleFact }}</p>

            <div v-else class="rule-dialog__group" role="group" :aria-labelledby="KIND_LABEL_ID">
                <span :id="KIND_LABEL_ID" class="rule-dialog__label">Вид</span>
                <SelectButton
                    v-model="form.kind"
                    :options="CATEGORY_KIND_OPTIONS"
                    option-label="label"
                    option-value="value"
                    :allow-empty="false"
                    :aria-labelledby="KIND_LABEL_ID"
                />
            </div>

            <FormField label="Счёт" :input-id="ACCOUNT_INPUT_ID" :error="fieldErrors.account_id" is-required>
                <Select
                    v-model="form.accountId"
                    :input-id="ACCOUNT_INPUT_ID"
                    :aria-labelledby="ACCOUNT_LABEL_ID"
                    :pt="accountPassThrough"
                    :options="accountOptions"
                    option-label="label"
                    option-value="value"
                    placeholder="Выберите счёт"
                    :invalid="Boolean(fieldErrors.account_id)"
                    fluid
                    @change="checkAccount"
                />
            </FormField>

            <FormField label="Категория" :input-id="CATEGORY_INPUT_ID" :error="fieldErrors.category_id" is-required>
                <Select
                    v-model="form.categoryId"
                    :input-id="CATEGORY_INPUT_ID"
                    :aria-labelledby="CATEGORY_LABEL_ID"
                    :pt="categoryPassThrough"
                    :options="categoryOptions"
                    option-label="label"
                    option-value="value"
                    placeholder="Выберите категорию"
                    :invalid="Boolean(fieldErrors.category_id)"
                    filter
                    :filter-fields="SEARCH_FIELDS"
                    filter-placeholder="Поиск категории"
                    fluid
                    @change="checkCategory"
                />
            </FormField>

            <FormField :label="amountLabel" :input-id="AMOUNT_INPUT_ID" :error="fieldErrors.amount" is-required>
                <InputText
                    :id="AMOUNT_INPUT_ID"
                    v-model="form.amount"
                    v-bind="amountDescription"
                    class="money"
                    inputmode="decimal"
                    autocomplete="off"
                    :invalid="Boolean(fieldErrors.amount)"
                    fluid
                />
            </FormField>

            <template v-if="!isEditing">
                <div class="rule-dialog__group" role="group" :aria-labelledby="FREQUENCY_LABEL_ID">
                    <span :id="FREQUENCY_LABEL_ID" class="rule-dialog__label">Как часто</span>
                    <SelectButton
                        v-model="form.frequency"
                        :options="RULE_FREQUENCY_OPTIONS"
                        option-label="label"
                        option-value="value"
                        :allow-empty="false"
                        :aria-labelledby="FREQUENCY_LABEL_ID"
                    />
                </div>

                <FormField
                    :label="dayLabel"
                    :input-id="DAY_INPUT_ID"
                    :error="fieldErrors.day"
                    :hint="dayHint"
                    is-required
                >
                    <Select
                        v-model="form.day"
                        :input-id="DAY_INPUT_ID"
                        :aria-labelledby="DAY_LABEL_ID"
                        :pt="dayPassThrough"
                        :options="dayOptions"
                        option-label="label"
                        option-value="value"
                        :invalid="Boolean(fieldErrors.day)"
                        fluid
                    />
                </FormField>

                <FormField label="Начало" :input-id="START_INPUT_ID" :error="fieldErrors.start_date" :hint="START_HINT" is-required>
                    <DatePicker
                        v-model="form.startDate"
                        :input-id="START_INPUT_ID"
                        :pt="startPassThrough"
                        date-format="yy-mm-dd"
                        :invalid="Boolean(fieldErrors.start_date)"
                        show-icon
                        fluid
                        @date-select="checkStartDate"
                    />
                </FormField>
            </template>

            <FormField label="Конец срока" :input-id="END_INPUT_ID" :error="fieldErrors.end_date" :hint="END_HINT">
                <DatePicker
                    v-model="form.endDate"
                    :input-id="END_INPUT_ID"
                    :pt="endPassThrough"
                    date-format="yy-mm-dd"
                    :min-date="minEndDate"
                    :invalid="Boolean(fieldErrors.end_date)"
                    show-icon
                    show-button-bar
                    fluid
                    @date-select="checkEndDate"
                />
            </FormField>

            <Message v-if="willApplyToday" severity="info" :closable="false" :pt="POLITE_NOTICE_PASS_THROUGH">{{ todayPlanDateText }}</Message>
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

<style scoped>
.rule-dialog__group {
    display: grid;
    gap: 0.375rem;
}

.rule-dialog__label {
    font-size: 0.875rem;
    font-weight: 600;
}
</style>
