<script setup lang="ts">
import ConfirmDialog from "primevue/confirmdialog";
import ProgressSpinner from "primevue/progressspinner";
import Toast from "primevue/toast";
import { computed, ref } from "vue";
import { RouterView, useRoute, useRouter } from "vue-router";

import AppHeader from "./components/AppHeader.vue";
import LoadingStatus from "./components/LoadingStatus.vue";
import PageLoadFailure from "./components/PageLoadFailure.vue";
import { useDelayedFlag } from "./composables/useDelayedFlag";
import { navigationProgress } from "./router";
import { toastPassThrough } from "./theme/toastPassThrough";

// До 40rem, как и вся вёрстка, уведомление занимает ширину окна: фиксированные 25rem PrimeVue уходили бы за левый край
const TOAST_BREAKPOINTS = { "40rem": { width: "calc(100vw - 2rem)", right: "1rem", left: "1rem" } };

const route = useRoute();
const router = useRouter();
const isRouterReady = ref(false);
const hasStartFailed = ref(false);

const isStarting = computed(() => !isRouterReady.value && !hasStartFailed.value);
const isStartIndicatorVisible = useDelayedFlag(isStarting);
const hasHeader = computed(() => route.meta.isGuestOnly !== true);
const { hasFailed: hasNavigationFailed } = navigationProgress;

router
    .isReady()
    .then(() => {
        isRouterReady.value = true;
    })
    .catch(() => {
        hasStartFailed.value = true;
    });
</script>

<template>
    <Toast position="top-right" :breakpoints="TOAST_BREAKPOINTS" :pt="toastPassThrough" />
    <ConfirmDialog />

    <template v-if="isRouterReady">
        <AppHeader v-if="hasHeader" />
        <main class="app-content">
            <PageLoadFailure v-if="hasNavigationFailed" class="app-content__notice" />
            <RouterView />
        </main>
    </template>

    <main v-else-if="hasStartFailed" class="app-content">
        <PageLoadFailure />
    </main>

    <main v-else class="app-content app-content--starting" aria-label="Загрузка">
        <div class="app-content__start">
            <ProgressSpinner v-if="isStartIndicatorVisible" class="app-content__spinner" stroke-width="4" />
            <LoadingStatus class="app-content__caption" :is-active="isStartIndicatorVisible" text="Загрузка…" is-text-visible />
        </div>
    </main>
</template>

<style scoped>
.app-content {
    width: 100%;
    max-width: 72rem;
    margin: 0 auto;
    padding: 2rem 1.5rem 3rem;
}

.app-content__notice {
    margin-bottom: 1.5rem;
}

.app-content--starting {
    display: grid;
    min-height: 60vh;
    place-items: center;
}

.app-content__start {
    display: grid;
    justify-items: center;
    gap: 0.75rem;
}

.app-content__spinner {
    width: 3rem;
    height: 3rem;
}

/* Подпись объясняет спиннер и тогда, когда при уменьшенном движении он не вращается, а только меняет яркость */
.app-content__caption {
    color: var(--color-text-secondary);
    font-size: 0.875rem;
}

@media (max-width: 40rem) {
    .app-content {
        padding: 1.25rem 1rem 2rem;
    }
}
</style>
