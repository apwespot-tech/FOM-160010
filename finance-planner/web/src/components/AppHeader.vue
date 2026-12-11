<script setup lang="ts">
import { useQueryClient } from "@tanstack/vue-query";
import Button from "primevue/button";
import { computed, defineAsyncComponent, ref, useTemplateRef, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import LoadingStatus from "./LoadingStatus.vue";
import { STEADY_INDICATOR_OPTIONS, useDelayedFlag } from "../composables/useDelayedFlag";
import { useNotifier } from "../composables/useNotifier";
import { navigationProgress } from "../router";
import { useSessionStore } from "../stores/session";
import { readBusyAriaLabel } from "../utils/buttons";

interface NavigationLink {
    routeName: string;
    label: string;
}

const NAVIGATION_LINKS: NavigationLink[] = [
    { routeName: "dashboard", label: "Сводка" },
    { routeName: "accounts", label: "Счета" },
    { routeName: "operations", label: "Операции" },
    { routeName: "budgets", label: "Бюджеты" },
    { routeName: "goals", label: "Цели" },
    { routeName: "recurring", label: "Регулярные операции" },
];

// Диалог с выбором пояса нужен редко, поэтому его код грузится при первом открытии, а не вместе с каждой страницей
const ProfileDialog = defineAsyncComponent(() => import("./ProfileDialog.vue"));

const HOME_ROUTE = { name: "dashboard" };
const LOGIN_ROUTE = { name: "login" };

const session = useSessionStore();
const route = useRoute();
const router = useRouter();
const queryClient = useQueryClient();
const { notifyError } = useNotifier();

const isMenuOpen = ref(false);
const isLoggingOut = ref(false);
const isProfileOpen = ref(false);
const hasOpenedProfile = ref(false);
const menuButton = useTemplateRef<HTMLButtonElement>("menuButton");

const isLoggingOutVisible = useDelayedFlag(isLoggingOut);
// У кнопки-значка нет видимой подписи, поэтому имя для диктора есть всегда, а во время выхода оно говорит о ходе действия
const logOutAriaLabel = computed(() => readBusyAriaLabel(isLoggingOutVisible.value, "Выход…") ?? "Выйти");
const isNavigationIndicatorVisible = useDelayedFlag(navigationProgress.isPending, STEADY_INDICATOR_OPTIONS);
const username = computed(() => session.currentUser?.username ?? "");
const menuClasses = computed(() => ({ "app-header__menu--open": isMenuOpen.value }));

function toggleMenu(): void {
    isMenuOpen.value = !isMenuOpen.value;
}

// Меню узкого экрана закрывается клавишей Esc, как всплывающие окна, а фокус возвращается на кнопку «Меню»
function closeMenuByKeyboard(): void {
    if (!isMenuOpen.value) {
        return;
    }

    isMenuOpen.value = false;
    menuButton.value?.focus();
}

function buildLinkTarget(link: NavigationLink): { name: string } {
    return { name: link.routeName };
}

function openProfile(): void {
    hasOpenedProfile.value = true;
    isProfileOpen.value = true;
}

async function logOut(): Promise<void> {
    if (isLoggingOut.value) {
        return;
    }

    isLoggingOut.value = true;

    try {
        await session.logOut();
        queryClient.clear();
        await router.push(LOGIN_ROUTE);
    } catch (error) {
        notifyError(error);
    } finally {
        isLoggingOut.value = false;
    }
}

watch(
    () => route.fullPath,
    () => {
        isMenuOpen.value = false;
    },
);
</script>

<template>
    <header class="app-header">
        <div class="app-header__bar" @keydown.esc="closeMenuByKeyboard">
            <RouterLink class="brand" :to="HOME_ROUTE">
                <svg class="brand__mark" viewBox="0 0 32 32" aria-hidden="true">
                    <rect width="32" height="32" rx="8" />
                    <path d="M8 21.5 13.5 16l4 3.5L24 11" />
                    <circle cx="24" cy="11" r="2.25" />
                </svg>
                <span class="brand__title">Финансовый планер</span>
            </RouterLink>

            <template v-if="session.isAuthenticated">
                <button
                    ref="menuButton"
                    class="app-header__menu-button"
                    type="button"
                    aria-controls="main-navigation"
                    :aria-expanded="isMenuOpen"
                    @click="toggleMenu"
                >
                    Меню
                </button>

                <div id="main-navigation" class="app-header__menu" :class="menuClasses">
                    <nav class="app-nav" aria-label="Разделы">
                        <RouterLink
                            v-for="link in NAVIGATION_LINKS"
                            :key="link.routeName"
                            class="app-nav__link"
                            exact-active-class="app-nav__link--active"
                            :to="buildLinkTarget(link)"
                        >
                            {{ link.label }}
                        </RouterLink>
                    </nav>

                    <div class="app-header__user">
                        <span class="app-header__username" :title="username">{{ username }}</span>
                        <!-- Кнопки-значки с рамкой: подпись видна во всплывающей подсказке, а диктор читает её из aria-label -->
                        <div class="app-header__user-actions">
                            <Button
                                class="app-header__icon-button"
                                severity="secondary"
                                size="small"
                                outlined
                                aria-label="Профиль"
                                title="Профиль"
                                @click="openProfile"
                            >
                                <template #icon>
                                    <svg class="app-header__icon" viewBox="0 0 16 16" aria-hidden="true">
                                        <circle cx="8" cy="5.25" r="2.75" />
                                        <path d="M2.75 14c.6-2.6 2.6-4.25 5.25-4.25s4.65 1.65 5.25 4.25" />
                                    </svg>
                                </template>
                            </Button>
                            <Button
                                class="app-header__icon-button"
                                severity="secondary"
                                size="small"
                                outlined
                                :aria-label="logOutAriaLabel"
                                title="Выйти"
                                :loading="isLoggingOutVisible"
                                :disabled="isLoggingOut"
                                :aria-busy="isLoggingOut"
                                @click="logOut"
                            >
                                <template #icon>
                                    <svg class="app-header__icon" viewBox="0 0 16 16" aria-hidden="true">
                                        <path d="M6.5 2.75H3.75a1 1 0 0 0-1 1v8.5a1 1 0 0 0 1 1H6.5M10.25 5l3 3-3 3M13.25 8H6" />
                                    </svg>
                                </template>
                            </Button>
                        </div>
                    </div>
                </div>

                <ProfileDialog v-if="hasOpenedProfile" v-model:visible="isProfileOpen" />
            </template>

            <RouterLink v-else class="app-header__login-link" :to="LOGIN_ROUTE">Войти</RouterLink>
        </div>

        <div v-if="isNavigationIndicatorVisible" class="app-header__progress" aria-hidden="true" />
        <LoadingStatus :is-active="isNavigationIndicatorVisible" text="Загрузка раздела…" />
    </header>
</template>

<style scoped>
.app-header {
    border-bottom: 1px solid var(--color-border);
    background: var(--color-surface);
}

/* Полоса перехода прижата к верхнему краю окна и не сдвигает страницу. Шапка не закреплена, а переход часто начинается
   со ссылки внизу длинной страницы: у шапки полосу не было бы видно. Бегущий отрезок не обещает долю загрузки,
   он только показывает, что переход идёт */
.app-header__progress {
    position: fixed;
    top: 0;
    right: 0;
    left: 0;
    z-index: 1000;
    height: 0.1875rem;
    overflow: hidden;
}

.app-header__progress::before {
    content: "";
    position: absolute;
    top: 0;
    bottom: 0;
    left: 0;
    width: 40%;
    background: var(--color-accent);
    animation: app-header-progress 1.4s ease-in-out infinite;
}

@keyframes app-header-progress {
    from {
        transform: translateX(-100%);
    }

    to {
        transform: translateX(250%);
    }
}

/* Бегущий отрезок при уменьшенном движении замер бы за краем: полоса становится сплошной и медленно меняет яркость,
   как спиннеры (loading-pulse в main.css) */
@media (prefers-reduced-motion: reduce) {
    .app-header__progress::before {
        width: 100%;
        animation: loading-pulse 2s ease-in-out infinite !important;
    }
}

.app-header__bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.75rem 1.5rem;
    max-width: 72rem;
    min-height: 4rem;
    margin: 0 auto;
    padding: 0.625rem 1.5rem;
}

.brand {
    display: inline-flex;
    align-items: center;
    gap: 0.625rem;
    border-radius: var(--radius-medium);
    color: var(--color-text);
    text-decoration: none;
}

.brand:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
}

.brand__mark {
    width: 2.25rem;
    height: 2.25rem;
    flex-shrink: 0;
}

.brand__mark rect {
    fill: var(--color-surface-raised);
}

.brand__mark path {
    fill: none;
    stroke: var(--color-accent);
    stroke-width: 2.75;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.brand__mark circle {
    fill: var(--color-success);
}

.brand__title {
    font-size: 1.0625rem;
    font-weight: 700;
    white-space: nowrap;
}

.app-header__menu-button {
    display: none;
}

.app-header__menu {
    display: flex;
    flex: 1;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem 1.5rem;
}

.app-nav {
    display: flex;
    flex-wrap: wrap;
    gap: 0.25rem;
}

.app-nav__link,
.app-header__login-link {
    display: inline-flex;
    align-items: center;
    min-height: 2.25rem;
    padding: 0 0.75rem;
    border-radius: var(--radius-medium);
    color: var(--color-text-secondary);
    font-size: 0.9375rem;
    font-weight: 600;
    text-decoration: none;
    transition: background-color 0.15s ease, color 0.15s ease;
}

.app-nav__link:hover,
.app-header__login-link:hover {
    background: var(--color-surface-raised);
    color: var(--color-text);
}

.app-nav__link:focus-visible,
.app-header__login-link:focus-visible,
.app-header__menu-button:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
}

.app-nav__link--active {
    background: var(--color-surface-raised);
    color: var(--color-text);
    box-shadow: inset 0 -0.125rem 0 var(--color-accent);
}

.app-header__login-link {
    margin-left: auto;
}

.app-header__user {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    min-width: 0;
    margin-left: auto;
}

.app-header__user-actions {
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.app-header__icon-button.p-button-icon-only {
    width: 2.25rem;
    height: 2.25rem;
}

.app-header__icon {
    width: 1rem;
    height: 1rem;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.app-header__username {
    overflow: hidden;
    max-width: 12rem;
    color: var(--color-text-secondary);
    font-size: 0.875rem;
    text-overflow: ellipsis;
    white-space: nowrap;
}

@media (max-width: 40rem) {
    .app-header__bar {
        justify-content: space-between;
        column-gap: 0.75rem;
        padding: 0.625rem 1rem;
    }

    .brand__title {
        font-size: 1rem;
    }

    .app-header__menu-button {
        display: inline-flex;
        align-items: center;
        min-height: 2.5rem;
        padding: 0 0.75rem;
        border: 1px solid var(--color-border-strong);
        border-radius: var(--radius-medium);
        background: transparent;
        color: var(--color-text);
        font: inherit;
        font-size: 0.9375rem;
        font-weight: 600;
        cursor: pointer;
    }

    .app-header__menu {
        display: none;
        flex-basis: 100%;
        flex-direction: column;
        align-items: stretch;
    }

    .app-header__menu--open {
        display: flex;
    }

    .app-nav {
        flex-direction: column;
    }

    .app-nav__link {
        min-height: 2.75rem;
    }

    .app-header__user {
        justify-content: space-between;
        margin-left: 0;
        padding-top: 0.75rem;
        border-top: 1px solid var(--color-border);
    }

    /* В меню телефона кнопки-значки крупнее, как кнопки строк таблиц: в цель 2.75rem пальцем попасть легче */
    .app-header__icon-button.p-button-icon-only {
        width: 2.75rem;
        height: 2.75rem;
    }
}

/* При ширине меньше 360 px логотип с названием, промежуток и кнопка «Меню» не помещались в строку, и кнопка уходила
   под логотип */
@media (max-width: 22.4375rem) {
    .brand__title {
        font-size: 0.9375rem;
    }
}
</style>
