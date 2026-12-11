import { mount } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Toast from "primevue/toast";
import ToastService from "primevue/toastservice";
import { useToast } from "primevue/usetoast";
import { afterEach, describe, expect, it } from "vitest";
import { defineComponent, h, nextTick, onMounted } from "vue";

import { toastPassThrough } from "./toastPassThrough";

// Уведомления добавляются после монтирования: Toast принимает их только тогда, когда уже стоит на странице
const ToastProbe = defineComponent(() => {
    const toast = useToast();

    onMounted(() => {
        toast.add({ severity: "success", summary: "Счёт удалён", life: 6000 });
        toast.add({ severity: "info", summary: "Переносить нечего", life: 6000 });
        toast.add({ severity: "error", summary: "Не получилось", life: 6000 });
    });

    return () => h(Toast, { pt: toastPassThrough });
});

afterEach(() => {
    document.body.innerHTML = "";
});

function readMessage(summary: string): Element | undefined {
    const messages = Array.from(document.body.querySelectorAll(".p-toast-message"));

    return messages.find((message) => message.textContent?.includes(summary));
}

describe("toastPassThrough", () => {
    it("announces success and info through the polite region around them, while a failure still interrupts", async () => {
        mount(ToastProbe, { attachTo: document.body, global: { plugins: [PrimeVue, ToastService] } });
        await nextTick();
        await nextTick();

        expect(document.body.querySelector(".p-toast")?.getAttribute("aria-live")).toBe("polite");
        expect(readMessage("Счёт удалён")?.hasAttribute("role")).toBe(false);
        expect(readMessage("Счёт удалён")?.hasAttribute("aria-live")).toBe(false);
        expect(readMessage("Переносить нечего")?.hasAttribute("role")).toBe(false);
        expect(readMessage("Не получилось")?.getAttribute("role")).toBe("alert");
        expect(readMessage("Не получилось")?.getAttribute("aria-live")).toBe("assertive");
    });
});
