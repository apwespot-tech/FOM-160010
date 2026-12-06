<script setup lang="ts">
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import SelectButton from "primevue/selectbutton";
import { computed, nextTick, ref, watch } from "vue";

import FormField from "./FormField.vue";
import { useCategoryMutations } from "../composables/useCategories";
import { useDelayedFlag } from "../composables/useDelayedFlag";
import { useFieldErrors } from "../composables/useFieldErrors";
import { useNotifier } from "../composables/useNotifier";
import { ApiError, describeError } from "../services/apiClient";
import type { Category, CategoryKind } from "../types/ledger";
import { buildCloseButtonProps } from "../utils/dialogs";
import { checkRequired } from "../utils/formChecks";
import { CATEGORY_KIND_OPTIONS } from "../utils/ledgerLabels";
import { NON_BREAKING_SPACE } from "../utils/money";

interface CategoryGroup {
    kind: CategoryKind;
    title: string;
    emptyText: string;
    items: Category[];
}

const NAME_MAX_LENGTH = 60;
const DEFAULT_KIND: CategoryKind = "expense";
const NAME_INPUT_ID = "category-new-name";
const KIND_LABEL_ID = "category-new-kind-label";
const RENAME_INPUT_ID = "category-rename-name";
const RENAME_ERROR_ID = "category-rename-error";
const NAME_TOO_LONG_TEXT = `Название не длиннее ${NAME_MAX_LENGTH}${NON_BREAKING_SPACE}знаков`;
// Поле нового названия одно, ошибку другого поля сервер вернёт текстом над списками
const SHOWN_FIELD_NAMES = ["name"];
const MISSING_CODE = "not_found";
const COMMON_FACT = "Общие категории есть у всех пользователей, их нельзя переименовать или удалить";

const props = defineProps<{
    categories: Category[];
}>();

const isVisible = defineModel<boolean>("visible", { required: true });

const { createMutation, deleteMutation, renameMutation } = useCategoryMutations();
const { notifySuccess } = useNotifier();
const { clearFieldErrors, describeInput, fieldErrors, hasFieldErrors, placeFieldErrors, setFieldError } = useFieldErrors();

const newName = ref("");
const newKind = ref<CategoryKind>(DEFAULT_KIND);
const editingId = ref<number | null>(null);
const editName = ref("");
const renameError = ref("");
const confirmingId = ref<number | null>(null);
const listError = ref("");

const isBusy = computed(() => createMutation.isPending.value || renameMutation.isPending.value || deleteMutation.isPending.value);
const closeButtonProps = computed(() => buildCloseButtonProps(isBusy.value));
const isCreating = computed(() => createMutation.isPending.value);
const isRenaming = computed(() => renameMutation.isPending.value);
const isDeleting = computed(() => deleteMutation.isPending.value);
const isCreatingVisible = useDelayedFlag(isCreating);
const isRenamingVisible = useDelayedFlag(isRenaming);
const isDeletingVisible = useDelayedFlag(isDeleting);
const nameDescription = computed(() => describeInput(NAME_INPUT_ID, "name", { isRequired: true }));
const renameDescribedBy = computed(() => (renameError.value ? RENAME_ERROR_ID : undefined));

const groups = computed<CategoryGroup[]>(() => {
    const ownCategories = props.categories.filter((category) => !category.isCommon);

    return [
        {
            kind: "expense",
            title: "Свои категории расходов",
            emptyText: "Своих категорий расходов пока нет",
            items: ownCategories.filter((category) => category.kind === "expense"),
        },
        {
            kind: "income",
            title: "Свои категории доходов",
            emptyText: "Своих категорий доходов пока нет",
            items: ownCategories.filter((category) => category.kind === "income"),
        },
    ];
});

function buildRenameButtonId(category: Category): string {
    return `category-rename-${category.id}`;
}

function buildDeleteButtonId(category: Category): string {
    return `category-delete-${category.id}`;
}

function buildKeepButtonId(category: Category): string {
    return `category-keep-${category.id}`;
}

function readRenameInputLabel(category: Category): string {
    return `Новое название категории «${category.name}»`;
}

function readRenameLabel(category: Category): string {
    return `Переименовать категорию «${category.name}»`;
}

function readDeleteLabel(category: Category): string {
    return `Удалить категорию «${category.name}»`;
}

function buildQuestionId(category: Category): string {
    return `category-question-${category.id}`;
}

// Бюджеты бывают только у категорий расходов, поэтому о них предупреждает только вопрос про такую категорию
function readRemovalQuestion(category: Category): string {
    const question = `Удалить «${category.name}»?`;

    if (category.kind === "expense") {
        return `${question} Её бюджеты удалятся вместе с ней`;
    }

    return question;
}

function isMissingError(error: unknown): boolean {
    return error instanceof ApiError && error.code === MISSING_CODE;
}

// Строки уже может не быть: категорию удалили в другой вкладке, и список обновился. Тогда фокус встаёт на поле новой категории
function focusElement(elementId: string): void {
    void nextTick(() => {
        const element = document.getElementById(elementId) ?? document.getElementById(NAME_INPUT_ID);

        element?.focus();
    });
}

function clearNewNameError(): void {
    if (fieldErrors.value.name !== undefined) {
        setFieldError("name", null);
    }
}

function resetState(): void {
    newName.value = "";
    newKind.value = DEFAULT_KIND;
    editingId.value = null;
    confirmingId.value = null;
    renameError.value = "";
    listError.value = "";
    clearFieldErrors();
}

watch(isVisible, (isOpen) => {
    if (isOpen) {
        resetState();
    }
});

function checkNewName(): void {
    const requiredError = checkRequired(newName.value);
    const isTooLong = newName.value.trim().length > NAME_MAX_LENGTH;

    if (requiredError !== null) {
        setFieldError("name", requiredError);

        return;
    }

    setFieldError("name", isTooLong ? NAME_TOO_LONG_TEXT : null);
}

async function addCategory(): Promise<void> {
    if (isBusy.value) {
        return;
    }

    listError.value = "";

    checkNewName();

    // Фокус возвращается в поле названия: облачко с ошибкой видно, пока поле в фокусе
    if (hasFieldErrors()) {
        focusElement(NAME_INPUT_ID);

        return;
    }

    try {
        await createMutation.mutateAsync({ name: newName.value.trim(), kind: newKind.value });
        notifySuccess("Категория добавлена");
        newName.value = "";
        focusElement(NAME_INPUT_ID);
    } catch (error) {
        // Сбой сети или сервера к полю названия не относится и показывается общим сообщением
        const serverFieldErrors = error instanceof ApiError ? error.fieldErrors : {};
        const hiddenMessages = placeFieldErrors(serverFieldErrors, SHOWN_FIELD_NAMES);

        if (hiddenMessages.length > 0) {
            listError.value = hiddenMessages.join(". ");
        } else if (!hasFieldErrors()) {
            listError.value = describeError(error);
        } else {
            focusElement(NAME_INPUT_ID);
        }
    }
}

function startRename(category: Category): void {
    confirmingId.value = null;
    editingId.value = category.id;
    editName.value = category.name;
    renameError.value = "";
    listError.value = "";
    focusElement(RENAME_INPUT_ID);
}

function cancelRename(category: Category): void {
    editingId.value = null;
    renameError.value = "";
    focusElement(buildRenameButtonId(category));
}

function readRenameProblem(name: string): string | null {
    const requiredError = checkRequired(name);

    if (requiredError !== null) {
        return requiredError;
    }

    if (name.trim().length > NAME_MAX_LENGTH) {
        return NAME_TOO_LONG_TEXT;
    }

    return null;
}

async function saveRename(category: Category): Promise<void> {
    if (isBusy.value) {
        return;
    }

    listError.value = "";

    const name = editName.value.trim();
    const problem = readRenameProblem(name);

    if (problem !== null) {
        renameError.value = problem;
        focusElement(RENAME_INPUT_ID);

        return;
    }

    // Без изменений запрос не нужен
    if (name === category.name) {
        cancelRename(category);

        return;
    }

    try {
        await renameMutation.mutateAsync({ categoryId: category.id, name });
        notifySuccess("Категория переименована");
        cancelRename(category);
    } catch (error) {
        // Удалённой в другой вкладке категории уже нет в списке: сообщение показывается над списками, а не в исчезнувшей строке
        if (isMissingError(error)) {
            editingId.value = null;
            listError.value = describeError(error);
            focusElement(NAME_INPUT_ID);

            return;
        }

        const fieldMessage = error instanceof ApiError ? error.fieldErrors.name : undefined;

        renameError.value = fieldMessage ?? describeError(error);
        focusElement(RENAME_INPUT_ID);
    }
}

// Подтверждение удаления встроено в строку: второй диалог поверх этого закрылся бы вместе с ним по Esc
function askRemoval(category: Category): void {
    editingId.value = null;
    confirmingId.value = category.id;
    listError.value = "";
    focusElement(buildKeepButtonId(category));
}

function keepCategory(category: Category): void {
    confirmingId.value = null;
    focusElement(buildDeleteButtonId(category));
}

async function removeCategory(category: Category): Promise<void> {
    if (isBusy.value) {
        return;
    }

    listError.value = "";

    try {
        await deleteMutation.mutateAsync(category.id);
        notifySuccess("Категория удалена");
        confirmingId.value = null;
        focusElement(NAME_INPUT_ID);
    } catch (error) {
        confirmingId.value = null;
        listError.value = describeError(error);
        focusElement(buildDeleteButtonId(category));
    }
}

// Esc внутри строки отменяет только правку или удаление, а не закрывает весь диалог
function cancelRowAction(event: KeyboardEvent, category: Category): void {
    event.stopPropagation();

    // Пока запрос идёт, правка и подтверждение остаются открытыми: ответ с ошибкой должен попасть в видимую строку
    if (isBusy.value) {
        return;
    }

    if (editingId.value === category.id) {
        cancelRename(category);

        return;
    }

    keepCategory(category);
}

function close(): void {
    isVisible.value = false;
}
</script>

<template>
    <Dialog v-model:visible="isVisible" header="Категории" modal :draggable="false" :close-on-escape="!isBusy" :close-button-props="closeButtonProps">
        <div class="dialog-form categories-dialog">
            <form class="categories-dialog__add" novalidate @submit.prevent="addCategory">
                <FormField label="Новая категория" :input-id="NAME_INPUT_ID" :error="fieldErrors.name" is-required>
                    <InputText
                        :id="NAME_INPUT_ID"
                        v-model="newName"
                        v-bind="nameDescription"
                        :maxlength="NAME_MAX_LENGTH"
                        :invalid="Boolean(fieldErrors.name)"
                        autocomplete="off"
                        autofocus
                        fluid
                        @update:model-value="clearNewNameError"
                    />
                </FormField>

                <div class="categories-dialog__kind" role="group" :aria-labelledby="KIND_LABEL_ID">
                    <span :id="KIND_LABEL_ID" class="categories-dialog__label">Вид</span>
                    <SelectButton
                        v-model="newKind"
                        :options="CATEGORY_KIND_OPTIONS"
                        option-label="label"
                        option-value="value"
                        :allow-empty="false"
                        :aria-labelledby="KIND_LABEL_ID"
                    />
                </div>

                <div>
                    <Button type="submit" label="Добавить категорию" :loading="isCreatingVisible" :disabled="isBusy" :aria-busy="isCreating" />
                </div>
            </form>

            <Message v-if="listError" severity="error" :closable="false">{{ listError }}</Message>

            <section v-for="group in groups" :key="group.kind" class="categories-dialog__group" :aria-label="group.title">
                <h2 class="categories-dialog__title">{{ group.title }}</h2>
                <p v-if="group.items.length === 0" class="categories-dialog__empty">{{ group.emptyText }}</p>

                <ul v-else class="categories-dialog__list">
                    <li v-for="category in group.items" :key="category.id" class="categories-dialog__row">
                        <div v-if="editingId === category.id" class="categories-dialog__editor" @keydown.esc="cancelRowAction($event, category)">
                            <InputText
                                :id="RENAME_INPUT_ID"
                                v-model="editName"
                                :aria-label="readRenameInputLabel(category)"
                                :aria-describedby="renameDescribedBy"
                                :aria-invalid="Boolean(renameError)"
                                :invalid="Boolean(renameError)"
                                :maxlength="NAME_MAX_LENGTH"
                                autocomplete="off"
                                fluid
                                @keydown.enter.prevent="saveRename(category)"
                            />
                            <div class="categories-dialog__row-actions">
                                <Button
                                    label="Сохранить"
                                    size="small"
                                    :loading="isRenamingVisible"
                                    :disabled="isBusy"
                                    :aria-busy="isRenaming"
                                    @click="saveRename(category)"
                                />
                                <Button
                                    label="Отмена"
                                    size="small"
                                    severity="secondary"
                                    outlined
                                    :disabled="isBusy"
                                    @click="cancelRename(category)"
                                />
                            </div>
                            <p v-if="renameError" :id="RENAME_ERROR_ID" class="categories-dialog__error" role="alert">{{ renameError }}</p>
                        </div>

                        <div
                            v-else-if="confirmingId === category.id"
                            class="categories-dialog__confirm"
                            role="group"
                            :aria-labelledby="buildQuestionId(category)"
                            @keydown.esc="cancelRowAction($event, category)"
                        >
                            <p :id="buildQuestionId(category)">{{ readRemovalQuestion(category) }}</p>
                            <div class="categories-dialog__row-actions">
                                <Button
                                    :id="buildKeepButtonId(category)"
                                    label="Отмена"
                                    size="small"
                                    severity="secondary"
                                    outlined
                                    :disabled="isBusy"
                                    @click="keepCategory(category)"
                                />
                                <Button
                                    label="Удалить категорию"
                                    size="small"
                                    severity="danger"
                                    :loading="isDeletingVisible"
                                    :disabled="isBusy"
                                    :aria-busy="isDeleting"
                                    @click="removeCategory(category)"
                                />
                            </div>
                        </div>

                        <template v-else>
                            <span class="categories-dialog__name" :title="category.name">{{ category.name }}</span>
                            <div class="categories-dialog__row-actions">
                                <Button
                                    :id="buildRenameButtonId(category)"
                                    label="Переименовать"
                                    size="small"
                                    severity="secondary"
                                    text
                                    :aria-label="readRenameLabel(category)"
                                    :disabled="isBusy"
                                    @click="startRename(category)"
                                />
                                <Button
                                    :id="buildDeleteButtonId(category)"
                                    label="Удалить"
                                    size="small"
                                    severity="danger"
                                    text
                                    :aria-label="readDeleteLabel(category)"
                                    :disabled="isBusy"
                                    @click="askRemoval(category)"
                                />
                            </div>
                        </template>
                    </li>
                </ul>
            </section>

            <p class="dialog-form__fact">{{ COMMON_FACT }}</p>

            <div class="dialog-form__actions">
                <Button type="button" label="Закрыть" severity="secondary" outlined :disabled="isBusy" @click="close" />
            </div>
        </div>
    </Dialog>
</template>

<style scoped>
.categories-dialog__add {
    display: grid;
    gap: 0.875rem;
    padding-bottom: 1.25rem;
    border-bottom: 1px solid var(--color-border);
}

.categories-dialog__kind {
    display: grid;
    gap: 0.375rem;
}

.categories-dialog__label,
.categories-dialog__title {
    font-size: 0.875rem;
    font-weight: 600;
}

.categories-dialog__group {
    display: grid;
    gap: 0.5rem;
}

.categories-dialog__empty {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

.categories-dialog__list {
    display: grid;
    gap: 0.25rem;
    margin: 0;
    padding: 0;
    list-style: none;
}

.categories-dialog__row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.25rem 0.75rem;
    min-height: 2.5rem;
}

.categories-dialog__name {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.categories-dialog__row-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.25rem 0.5rem;
}

.categories-dialog__editor,
.categories-dialog__confirm {
    display: grid;
    gap: 0.5rem;
    width: 100%;
    padding: 0.5rem 0;
}

.categories-dialog__error {
    color: var(--color-danger);
    font-size: 0.8125rem;
}
</style>
