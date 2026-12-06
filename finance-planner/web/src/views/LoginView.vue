<script setup lang="ts">
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import { computed, reactive, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import AuthCard from "../components/AuthCard.vue";
import FormField from "../components/FormField.vue";
import PasswordField from "../components/PasswordField.vue";
import { useDelayedFlag } from "../composables/useDelayedFlag";
import { useFieldErrors } from "../composables/useFieldErrors";
import { ApiError, describeError } from "../services/apiClient";
import { useSessionStore } from "../stores/session";
import { readBusyAriaLabel } from "../utils/buttons";
import { checkRequired } from "../utils/formChecks";
import { buildReturnQuery, readReturnPath } from "../utils/returnPath";

const STATUS_ROUTE = { name: "status" };
const FORM_ID = "login-form";
const USERNAME_INPUT_ID = "login-username";
const PASSWORD_INPUT_ID = "login-password";
const INVALID_CREDENTIALS_TEXT = "Неверный логин или пароль";

const session = useSessionStore();
const route = useRoute();
const router = useRouter();
const {
    clearErrorsOnChange,
    describeInput,
    fieldErrors,
    focusFirstInvalidField,
    hasFieldErrors,
    replaceFieldErrors,
    setFieldError,
} = useFieldErrors();

const form = reactive({ username: "", password: "" });

clearErrorsOnChange({
    username: () => form.username,
    password: () => form.password,
});

const formError = ref("");
const isSubmitting = ref(false);

const isSubmittingVisible = useDelayedFlag(isSubmitting);
const submitAriaLabel = computed(() => readBusyAriaLabel(isSubmittingVisible.value, "Вход…"));
const usernameDescription = computed(() => describeInput(USERNAME_INPUT_ID, "username", { isRequired: true }));
const passwordDescription = computed(() => describeInput(PASSWORD_INPUT_ID, "password", { isRequired: true }));
const registerRoute = computed(() => ({ name: "register", query: buildReturnQuery(route.query.next) }));

function checkUsername(): void {
    setFieldError("username", checkRequired(form.username));
}

function checkPassword(): void {
    setFieldError("password", checkRequired(form.password));
}

function showSubmitError(error: unknown): void {
    if (error instanceof ApiError && error.code === "invalid_credentials") {
        formError.value = INVALID_CREDENTIALS_TEXT;

        return;
    }

    const hasServerFieldErrors = error instanceof ApiError && Object.keys(error.fieldErrors).length > 0;

    if (hasServerFieldErrors) {
        replaceFieldErrors(error.fieldErrors);
        void focusFirstInvalidField(FORM_ID);

        return;
    }

    formError.value = describeError(error);
}

async function submit(): Promise<void> {
    if (isSubmitting.value) {
        return;
    }

    formError.value = "";
    checkUsername();
    checkPassword();

    if (hasFieldErrors()) {
        void focusFirstInvalidField(FORM_ID);

        return;
    }

    isSubmitting.value = true;

    try {
        await session.logIn(form.username, form.password);
        await router.replace(readReturnPath(route.query.next));
    } catch (error) {
        showSubmitError(error);
    } finally {
        isSubmitting.value = false;
    }
}
</script>

<template>
    <AuthCard title="Вход">
        <form :id="FORM_ID" class="auth-form" novalidate @submit.prevent="submit">
            <FormField label="Логин" :input-id="USERNAME_INPUT_ID" :error="fieldErrors.username" is-required>
                <InputText
                    :id="USERNAME_INPUT_ID"
                    v-model="form.username"
                    v-bind="usernameDescription"
                    autocomplete="username"
                    autocapitalize="none"
                    spellcheck="false"
                    :invalid="Boolean(fieldErrors.username)"
                    fluid
                />
            </FormField>

            <FormField label="Пароль" :input-id="PASSWORD_INPUT_ID" :error="fieldErrors.password" is-required>
                <PasswordField
                    v-model="form.password"
                    :input-id="PASSWORD_INPUT_ID"
                    autocomplete="current-password"
                    :description="passwordDescription"
                    :is-invalid="Boolean(fieldErrors.password)"
                />
            </FormField>

            <Message v-if="formError" severity="error" :closable="false">{{ formError }}</Message>

            <Button
                type="submit"
                label="Войти"
                :aria-label="submitAriaLabel"
                :loading="isSubmittingVisible"
                :disabled="isSubmitting"
                :aria-busy="isSubmitting"
                fluid
            />
        </form>

        <p class="auth-links">
            <span>Нет аккаунта?</span>
            <RouterLink :to="registerRoute">Зарегистрироваться</RouterLink>
        </p>
        <p class="auth-links">
            <RouterLink :to="STATUS_ROUTE">Состояние сервисов</RouterLink>
        </p>
    </AuthCard>
</template>
