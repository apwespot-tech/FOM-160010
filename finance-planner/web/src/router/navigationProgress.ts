import { ref } from "vue";
import type { Ref } from "vue";
import type { RouteLocationNormalized, Router } from "vue-router";

export interface NavigationProgress {
    isPending: Ref<boolean>;
    hasFailed: Ref<boolean>;
}

// Переход занят, пока роутер проверяет сессию и ждёт файл страницы: каждая страница грузится отдельным файлом при первом
// открытии, и на медленной сети пункт меню без отклика выглядел бы неработающим
export function trackNavigation(router: Router): NavigationProgress {
    const isPending = ref(false);
    const hasFailed = ref(false);
    // Роутер передаёт охранникам, afterEach и onError один и тот же объект цели. Новый переход вытесняет прежний,
    // и окончание прежнего с отменой не гасит индикатор, пока новый ещё грузится
    let latestTarget: RouteLocationNormalized | null = null;

    // Пометка о сбое ставится при ошибке загрузки, снимается удачным переходом, а при null остаётся прежней
    function finish(target: RouteLocationNormalized, failedState: boolean | null): void {
        if (target !== latestTarget) {
            return;
        }

        latestTarget = null;
        isPending.value = false;

        if (failedState !== null) {
            hasFailed.value = failedState;
        }
    }

    router.beforeEach((to) => {
        latestTarget = to;
        isPending.value = true;
    });

    // Отказ без ошибки, например отменённый переход, сбоем загрузки не считается и прежнюю пометку о сбое не снимает
    router.afterEach((to, _from, failure) => {
        finish(to, failure === undefined ? false : null);
    });

    // Файл страницы не пришёл, например старая вкладка после обновления сборки получила 404: прежняя страница остаётся,
    // а приложение предлагает обновить страницу
    router.onError((_error, to) => {
        finish(to, true);
    });

    return { isPending, hasFailed };
}
