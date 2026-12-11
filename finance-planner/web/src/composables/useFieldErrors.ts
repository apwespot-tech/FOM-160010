import { nextTick, ref, watch } from "vue";

import type { FieldErrors } from "../types/api";
import { buildErrorId, buildHintId } from "../utils/formIds";

export type InputDescription = Record<string, string | undefined>;

export interface InputDescriptionOptions {
    hasHint?: boolean;
    isRequired?: boolean;
}

export function useFieldErrors() {
    const fieldErrors = ref<FieldErrors>({});

    function setFieldError(fieldName: string, message: string | null): void {
        const nextErrors = { ...fieldErrors.value };

        if (message === null) {
            delete nextErrors[fieldName];
        } else {
            nextErrors[fieldName] = message;
        }

        fieldErrors.value = nextErrors;
    }

    function replaceFieldErrors(errors: FieldErrors): void {
        fieldErrors.value = { ...errors };
    }

    // Ошибка поля, которого нет на экране, не видна, а кнопку сохранения молча блокировала бы. Поэтому под полями остаются
    // только ошибки показанных полей, а тексты остальных возвращаются вызывающему для общего сообщения формы
    function placeFieldErrors(errors: FieldErrors, shownFieldNames: readonly string[]): string[] {
        const placedErrors: FieldErrors = {};
        const hiddenMessages: string[] = [];

        for (const [fieldName, message] of Object.entries(errors)) {
            if (shownFieldNames.includes(fieldName)) {
                placedErrors[fieldName] = message;
            } else {
                hiddenMessages.push(message);
            }
        }

        fieldErrors.value = placedErrors;

        return hiddenMessages;
    }

    function clearFieldErrors(): void {
        fieldErrors.value = {};
    }

    function hasFieldErrors(): boolean {
        return Object.keys(fieldErrors.value).length > 0;
    }

    function readDescriptionId(inputId: string, fieldName: string, hasHint: boolean): string | undefined {
        if (fieldName in fieldErrors.value) {
            return buildErrorId(inputId);
        }

        if (hasHint) {
            return buildHintId(inputId);
        }

        return undefined;
    }

    // Связывает поле с ошибкой или подсказкой под ним, чтобы экранный диктор прочитал их вместе с полем
    function describeInput(inputId: string, fieldName: string, options: InputDescriptionOptions = {}): InputDescription {
        const hasError = fieldName in fieldErrors.value;

        return {
            "aria-describedby": readDescriptionId(inputId, fieldName, options.hasHint === true),
            "aria-invalid": hasError ? "true" : undefined,
            "aria-required": options.isRequired === true ? "true" : undefined,
        };
    }

    // Ошибка поля пропадает с первым же изменением его значения: человек начал исправлять, и облачко с красной рамкой
    // больше не нужны. Заново поля проверяются при сохранении. Ключи — имена полей API, значения читают поле формы
    function clearErrorsOnChange(fieldReaders: Record<string, () => unknown>): void {
        for (const [fieldName, readField] of Object.entries(fieldReaders)) {
            watch(readField, () => {
                if (fieldName in fieldErrors.value) {
                    setFieldError(fieldName, null);
                }
            });
        }
    }

    // После неудачного сохранения фокус встаёт на первое поле с ошибкой: под ним появляется облачко с текстом, а экранный
    // диктор читает подпись поля вместе с ошибкой. Поле выбора PrimeVue фокусируется через span с ролью combobox
    async function focusFirstInvalidField(formId: string): Promise<void> {
        await nextTick();

        const invalidField = document.getElementById(formId)?.querySelector("[data-invalid=\"true\"]");
        const focusTarget = invalidField?.querySelector<HTMLElement>("input, textarea, [role=\"combobox\"], [tabindex=\"0\"]");

        focusTarget?.focus();
    }

    return {
        clearErrorsOnChange,
        clearFieldErrors,
        describeInput,
        fieldErrors,
        focusFirstInvalidField,
        hasFieldErrors,
        placeFieldErrors,
        replaceFieldErrors,
        setFieldError,
    };
}
