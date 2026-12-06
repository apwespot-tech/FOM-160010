<script setup lang="ts">
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import { computed, reactive, ref, watch } from "vue";

import FormField from "./FormField.vue";
import InfoNote from "./InfoNote.vue";
import { useBudgetMutations } from "../composables/useBudgets";
import { useDelayedFlag } from "../composables/useDelayedFlag";
import { useFieldErrors } from "../composables/useFieldErrors";
import { useNotifier } from "../composables/useNotifier";
import { ApiError, describeError, LOST_RESPONSE_DIALOG_HINT } from "../services/apiClient";
import type { Category } from "../types/ledger";
import type { Budget } from "../types/planning";
import { readBusyAriaLabel } from "../utils/buttons";
import { buildCategoryOption } from "../utils/categoryOptions";
import { buildCloseButtonProps } from "../utils/dialogs";
import { buildLabelId } from "../utils/formIds";
import { formatMonthNameInText } from "../utils/months";
import { isZeroAmount, NON_BREAKING_SPACE, normalizeAmountInput } from "../utils/money";
import { SEARCH_FIELDS } from "../utils/search";

interface BudgetForm {
    categoryId: number | null;
    limitAmount: string;
}

const FORM_ID = "budget-form";
const CATEGORY_INPUT_ID = "budget-category";
const CATEGORY_LABEL_ID = buildLabelId(CATEGORY_INPUT_ID);
const LIMIT_INPUT_ID = "budget-limit";
const AMOUNT_FORMAT_TEXT = `Введите сумму числом, например 20${NON_BREAKING_SPACE}000`;
const CREATE_FIELD_NAMES = ["category_id", "limit_amount"];
const EDIT_FIELD_NAMES = ["limit_amount"];
const AMOUNT_NOT_POSITIVE_TEXT = "Лимит должен быть больше нуля";
const MISSING_NAME = "нет данных";

const props = defineProps<{
    budget: Budget | null;
    month: string;
    categories: Category[];
    takenCategoryIds: ReadonlySet<number>;
}>();

const isVisible = defineModel<boolean>("visible", { required: true });

const { createMutation, updateMutation } = useBudgetMutations();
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

const form = reactive<BudgetForm>({
    categoryId: null,
    limitAmount: "",
});

clearErrorsOnChange({
    category_id: () => form.categoryId,
    limit_amount: () => form.limitAmount,
});

const formError = ref("");

const isEditing = computed(() => props.budget !== null);
const header = computed(() => (isEditing.value ? "Изменить бюджет" : "Новый бюджет"));
const isSaving = computed(() => createMutation.isPending.value || updateMutation.isPending.value);
const isSavingVisible = useDelayedFlag(isSaving);
const saveAriaLabel = computed(() => readBusyAriaLabel(isSavingVisible.value, "Сохранение…"));
const closeButtonProps = computed(() => buildCloseButtonProps(isSaving.value));
const monthName = computed(() => formatMonthNameInText(props.month));
const limitDescription = computed(() => describeInput(LIMIT_INPUT_ID, "limit_amount", { isRequired: true }));

// Бюджет заводится по категории расходов, у которой в этом месяце бюджета ещё нет: повтор сервер всё равно отклонит
const categoryOptions = computed(() => {
    const freeCategories = props.categories.filter((category) => category.kind === "expense" && !props.takenCategoryIds.has(category.id));

    return freeCategories.map(buildCategoryOption);
});

const fact = computed(() => {
    const budget = props.budget;

    if (budget === null) {
        return `Бюджет на ${monthName.value}`;
    }

    const categoryName = props.categories.find((category) => category.id === budget.categoryId)?.name ?? MISSING_NAME;

    return `${categoryName}, ${monthName.value}. Категория и месяц не меняются`;
});

// Поле выбора PrimeVue передаёт связи с ошибкой своему фокусируемому элементу через pass-through.
// При создании фокус ставится на категорию, при правке на лимит: иначе он попал бы на крестик закрытия
const categoryPassThrough = computed(() => ({
    label: { ...describeInput(CATEGORY_INPUT_ID, "category_id", { isRequired: true }), autofocus: !isEditing.value },
}));

function resetForm(): void {
    form.categoryId = null;
    form.limitAmount = props.budget?.limitAmount ?? "";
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

function checkCategory(): void {
    setFieldError("category_id", form.categoryId === null ? "Выберите категорию" : null);
}

function checkLimit(): void {
    const normalizedAmount = normalizeAmountInput(form.limitAmount, true);

    if (normalizedAmount === null) {
        setFieldError("limit_amount", AMOUNT_FORMAT_TEXT);

        return;
    }

    const isPositive = !normalizedAmount.startsWith("-") && !isZeroAmount(normalizedAmount);

    setFieldError("limit_amount", isPositive ? null : AMOUNT_NOT_POSITIVE_TEXT);
}

function close(): void {
    isVisible.value = false;
}

function showSaveError(error: unknown): void {
    const shownFieldNames = isEditing.value ? EDIT_FIELD_NAMES : CREATE_FIELD_NAMES;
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

async function saveBudget(limitAmount: string): Promise<void> {
    const budget = props.budget;

    if (budget === null) {
        if (form.categoryId === null) {
            return;
        }

        await createMutation.mutateAsync({ categoryId: form.categoryId, month: props.month, limitAmount });
        notifySuccess("Бюджет добавлен");

        return;
    }

    // Без изменений запрос не нужен, диалог просто закрывается
    if (limitAmount === budget.limitAmount) {
        return;
    }

    await updateMutation.mutateAsync({ budgetId: budget.id, limitAmount });
    notifySuccess("Бюджет сохранён");
}

async function save(): Promise<void> {
    if (isSaving.value) {
        return;
    }

    formError.value = "";

    if (!isEditing.value) {
        checkCategory();
    }

    checkLimit();

    const limitAmount = normalizeAmountInput(form.limitAmount);

    if (hasFieldErrors() || limitAmount === null) {
        void focusFirstInvalidField(FORM_ID);

        return;
    }

    try {
        await saveBudget(limitAmount);
        close();
    } catch (error) {
        showSaveError(error);
    }
}
</script>

<template>
    <Dialog v-model:visible="isVisible" :header="header" modal :draggable="false" :close-on-escape="!isSaving" :close-button-props="closeButtonProps">
        <form :id="FORM_ID" class="dialog-form" novalidate @submit.prevent="save">
            <InfoNote>{{ fact }}</InfoNote>

            <FormField v-if="!isEditing" label="Категория расходов" :input-id="CATEGORY_INPUT_ID" :error="fieldErrors.category_id" is-required>
                <Select
                    v-model="form.categoryId"
                    :input-id="CATEGORY_INPUT_ID"
                    :aria-labelledby="CATEGORY_LABEL_ID"
                    :pt="categoryPassThrough"
                    :options="categoryOptions"
                    option-label="label"
                    option-value="value"
                    placeholder="Выберите категорию"
                    empty-message="У всех категорий расходов уже есть бюджет на этот месяц"
                    :invalid="Boolean(fieldErrors.category_id)"
                    filter
                    :filter-fields="SEARCH_FIELDS"
                    filter-placeholder="Поиск категории"
                    fluid
                    @change="checkCategory"
                />
            </FormField>

            <FormField label="Лимит на месяц, ₽" :input-id="LIMIT_INPUT_ID" :error="fieldErrors.limit_amount" is-required>
                <InputText
                    :id="LIMIT_INPUT_ID"
                    v-model="form.limitAmount"
                    v-bind="limitDescription"
                    class="money"
                    inputmode="decimal"
                    autocomplete="off"
                    :autofocus="isEditing"
                    :invalid="Boolean(fieldErrors.limit_amount)"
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
