import { ref } from "vue";
import type { Ref } from "vue";
import type { Router } from "vue-router";

export interface NavigationProgress {
    isPending: Ref<boolean>;
    hasFailed: Ref<boolean>;
}

// Переход занят, пока роутер проверяет сессию и ждёт файл страницы: каждая страница грузится отдельным файлом при первом
// открытии, и на медленной сети пункт меню без отклика выглядел бы неработающим
export function trackNavigation(router: Router): NavigationProgress {
    const isPending = ref(false);
    const hasFailed = ref(false);

    router.beforeEach(() => {
        isPending.value = true;
    });

    router.afterEach((_to, _from, failure) => {
        isPending.value = false;

        if (failure === undefined) {
            hasFailed.value = false;
        }
    });

    // Файл страницы не пришёл, например старая вкладка после обновления сборки получила 404: прежняя страница остаётся,
    // а приложение предлагает обновить страницу
    router.onError(() => {
        isPending.value = false;
        hasFailed.value = true;
    });

    return { isPending, hasFailed };
}
