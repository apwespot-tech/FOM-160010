<script setup lang="ts">
import { computed } from "vue";

import { buildErrorId, buildHintId, buildLabelId } from "../utils/formIds";

const props = defineProps<{
    label: string;
    inputId: string;
    error?: string;
    hint?: string;
    isRequired?: boolean;
}>();

const labelId = computed(() => buildLabelId(props.inputId));
const errorId = computed(() => buildErrorId(props.inputId));
const hintId = computed(() => buildHintId(props.inputId));
const hasError = computed(() => Boolean(props.error));
// По этой отметке форма находит первое поле с ошибкой, чтобы поставить на него фокус после неудачного сохранения
const invalidMark = computed(() => (hasError.value ? "true" : undefined));

// Атрибут for связывает подпись только с полями ввода, а поле выбора PrimeVue — это span, поэтому его фокусирует щелчок по подписи
function focusField(): void {
    const field = document.getElementById(props.inputId);
    const isNativelyLabelled = field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement || field instanceof HTMLButtonElement;

    if (field !== null && !isNativelyLabelled) {
        field.focus();
    }
}
</script>

<template>
    <div class="form-field" :data-invalid="invalidMark">
        <label :id="labelId" class="form-field__label" :for="inputId" @click="focusField">
            {{ label }}
            <span v-if="isRequired" class="form-field__required" aria-hidden="true">*</span>
        </label>
        <div class="form-field__control">
            <slot />
            <p v-if="hasError" :id="errorId" class="form-field__bubble">
                <svg class="form-field__error-icon" viewBox="0 0 16 16" aria-hidden="true">
                    <circle cx="8" cy="8" r="7" />
                    <path d="M8 4.5v4.25M8 11.25v.25" />
                </svg>
                <span>{{ error }}</span>
            </p>
        </div>
        <p v-if="hint" :id="hintId" class="form-field__hint">{{ hint }}</p>
    </div>
</template>

<style scoped>
.form-field {
    display: grid;
    gap: 0.375rem;
    min-width: 0;
}

.form-field__label {
    font-size: 0.875rem;
    font-weight: 600;
}

.form-field__required {
    margin-left: 0.25rem;
    color: var(--color-danger);
}

.form-field__control {
    position: relative;
    min-width: 0;
}

.form-field__hint {
    color: var(--color-text-secondary);
    font-size: 0.8125rem;
}

/* Ошибка встаёт облачком под полем поверх подсказки и подписи следующего поля, поэтому форма не сдвигается. Облачко
   видно, пока поле в фокусе или под курсором: двух облачков сразу не бывает, а у других полей с ошибкой остаётся
   красная рамка. Экранный диктор читает ошибку вместе с полем через aria-describedby, и для этого текст всегда в разметке */
.form-field__bubble {
    position: absolute;
    top: calc(100% + 0.5rem);
    left: 0;
    z-index: 3;
    display: none;
    align-items: flex-start;
    gap: 0.375rem;
    max-width: 100%;
    padding: 0.4375rem 0.625rem;
    border: 1px solid var(--color-danger);
    border-radius: var(--radius-medium);
    background: var(--color-canvas);
    color: var(--color-text);
    font-size: 0.8125rem;
    box-shadow: 0 0.25rem 0.75rem rgb(0 0 0 / 0.35);
}

/* Хвостик облачка указывает на поле */
.form-field__bubble::before {
    content: "";
    position: absolute;
    top: -0.3125rem;
    left: 1rem;
    width: 0.5rem;
    height: 0.5rem;
    border-top: 1px solid var(--color-danger);
    border-left: 1px solid var(--color-danger);
    background: var(--color-canvas);
    transform: rotate(45deg);
}

.form-field:focus-within .form-field__bubble,
.form-field__control:hover .form-field__bubble {
    display: flex;
    animation: form-field-bubble-in 0.12s ease-out;
}

@keyframes form-field-bubble-in {
    from {
        opacity: 0;
    }
}

.form-field__error-icon {
    width: 1rem;
    height: 1rem;
    flex-shrink: 0;
    margin-top: 0.0625rem;
    color: var(--color-danger);
}

.form-field__error-icon circle {
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
}

.form-field__error-icon path {
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
}
</style>
