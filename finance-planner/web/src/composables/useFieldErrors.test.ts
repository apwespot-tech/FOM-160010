import { afterEach, describe, expect, it } from "vitest";
import { effectScope, nextTick, reactive } from "vue";

import { useFieldErrors } from "./useFieldErrors";

afterEach(() => {
    document.body.replaceChildren();
});

describe("clearErrorsOnChange", () => {
    it("drops the error of a field as soon as its value changes and keeps the others", async () => {
        const form = reactive({ name: "", amount: "" });
        const scope = effectScope();
        const fieldErrorsApi = scope.run(() => useFieldErrors());

        if (fieldErrorsApi === undefined) {
            throw new Error("Ошибки полей не созданы");
        }

        scope.run(() => fieldErrorsApi.clearErrorsOnChange({ name: () => form.name, amount: () => form.amount }));
        fieldErrorsApi.replaceFieldErrors({ name: "Заполните поле", amount: "Введите сумму" });

        form.name = "К";
        await nextTick();

        expect(fieldErrorsApi.fieldErrors.value).toEqual({ amount: "Введите сумму" });
        scope.stop();
    });
});

describe("focusFirstInvalidField", () => {
    it("puts the focus into the first field marked invalid inside the form", async () => {
        document.body.innerHTML = `
            <form id="operation-form">
                <div class="form-field"><input id="operation-note"></div>
                <div class="form-field" data-invalid="true"><span id="operation-account" role="combobox" tabindex="0"></span></div>
                <div class="form-field" data-invalid="true"><input id="operation-amount"></div>
            </form>`;
        const { focusFirstInvalidField } = useFieldErrors();

        await focusFirstInvalidField("operation-form");

        expect(document.activeElement?.id).toBe("operation-account");
    });
});

describe("describeInput", () => {
    it("points to the hint while the field has no error", () => {
        const { describeInput } = useFieldErrors();

        expect(describeInput("register-password", "password", { hasHint: true, isRequired: true })).toEqual({
            "aria-describedby": "register-password-hint",
            "aria-invalid": undefined,
            "aria-required": "true",
        });
    });

    it("points to the error and marks the field invalid", () => {
        const { describeInput, setFieldError } = useFieldErrors();

        setFieldError("amount", "Введите сумму");

        expect(describeInput("operation-amount", "amount", { hasHint: true })).toEqual({
            "aria-describedby": "operation-amount-error",
            "aria-invalid": "true",
            "aria-required": undefined,
        });
    });

    it("leaves a field without a hint and an error undescribed", () => {
        const { describeInput } = useFieldErrors();

        expect(describeInput("operation-note", "note")["aria-describedby"]).toBeUndefined();
    });
});

describe("placeFieldErrors", () => {
    it("keeps errors of shown fields and returns the others", () => {
        const { fieldErrors, placeFieldErrors } = useFieldErrors();
        const hiddenMessages = placeFieldErrors({ amount: "Сумма больше нуля", month: "Месяц в прошлом" }, ["amount", "category_id"]);

        expect(fieldErrors.value).toEqual({ amount: "Сумма больше нуля" });
        expect(hiddenMessages).toEqual(["Месяц в прошлом"]);
    });
});
