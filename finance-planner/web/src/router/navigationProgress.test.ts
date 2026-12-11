import { flushPromises } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { defineComponent, h } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";

import { trackNavigation } from "./navigationProgress";

const PlainPage = defineComponent(() => () => h("div"));

function createDeferredPage() {
    let resolvePage: (page: typeof PlainPage) => void = () => undefined;
    const pagePromise = new Promise<typeof PlainPage>((resolve) => {
        resolvePage = resolve;
    });

    return { pagePromise, resolvePage: () => resolvePage(PlainPage) };
}

function createTrackedRouter(slowPage: Promise<typeof PlainPage>, otherSlowPage: Promise<typeof PlainPage> = slowPage) {
    const router = createRouter({
        history: createMemoryHistory(),
        routes: [
            { path: "/", component: PlainPage },
            { path: "/slow", component: () => slowPage },
            { path: "/other", component: () => otherSlowPage },
            { path: "/broken", component: () => Promise.reject(new TypeError("Failed to fetch dynamically imported module")) },
        ],
    });
    const progress = trackNavigation(router);

    return { router, progress };
}

describe("trackNavigation", () => {
    it("marks the transition busy while the page file is loading", async () => {
        const { pagePromise, resolvePage } = createDeferredPage();
        const { router, progress } = createTrackedRouter(pagePromise);

        await router.push("/");
        expect(progress.isPending.value).toBe(false);

        // Охранники роутера идут в цепочке обещаний, поэтому флаг виден после того, как она дошла до загрузки файла страницы
        const navigation = router.push("/slow");
        await flushPromises();
        expect(progress.isPending.value).toBe(true);

        resolvePage();
        await navigation;

        expect(progress.isPending.value).toBe(false);
        expect(router.currentRoute.value.path).toBe("/slow");
    });

    it("stays busy while a newer transition still waits for its page file", async () => {
        const firstPage = createDeferredPage();
        const secondPage = createDeferredPage();
        const { router, progress } = createTrackedRouter(firstPage.pagePromise, secondPage.pagePromise);

        await router.push("/");
        const firstNavigation = router.push("/slow");
        await flushPromises();
        const secondNavigation = router.push("/other");
        await flushPromises();

        firstPage.resolvePage();
        await firstNavigation;
        expect(progress.isPending.value).toBe(true);

        secondPage.resolvePage();
        await secondNavigation;
        expect(progress.isPending.value).toBe(false);
        expect(router.currentRoute.value.path).toBe("/other");
    });

    it("keeps the previous page and reports a page file that did not load", async () => {
        const { pagePromise } = createDeferredPage();
        const { router, progress } = createTrackedRouter(pagePromise);

        await router.push("/");
        await router.push("/broken").catch(() => undefined);

        expect(progress.isPending.value).toBe(false);
        expect(progress.hasFailed.value).toBe(true);
        expect(router.currentRoute.value.path).toBe("/");
    });

    it("clears the failure after the next successful transition", async () => {
        const { pagePromise, resolvePage } = createDeferredPage();
        const { router, progress } = createTrackedRouter(pagePromise);

        await router.push("/");
        await router.push("/broken").catch(() => undefined);
        resolvePage();
        await router.push("/slow");

        expect(progress.hasFailed.value).toBe(false);
    });
});
