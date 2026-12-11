import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import LoadingStatus from "./LoadingStatus.vue";

describe("LoadingStatus", () => {
    it("keeps an empty live region on the page while nothing is loading", () => {
        const wrapper = mount(LoadingStatus, { props: { isActive: false, text: "Загрузка счетов…" } });
        const status = wrapper.get("[role=status]");

        expect(status.text()).toBe("");
        expect(status.classes()).toContain("visually-hidden");
    });

    it("puts the text into the same region when the indicator appears and clears it afterwards", async () => {
        const wrapper = mount(LoadingStatus, { props: { isActive: false, text: "Загрузка счетов…" } });
        const status = wrapper.get("[role=status]");

        await wrapper.setProps({ isActive: true });
        expect(wrapper.get("[role=status]").element).toBe(status.element);
        expect(status.text()).toBe("Загрузка счетов…");

        await wrapper.setProps({ isActive: false });
        expect(status.text()).toBe("");
    });

    it("can serve as the visible caption of a spinner", () => {
        const wrapper = mount(LoadingStatus, { props: { isActive: true, text: "Загрузка…", isTextVisible: true } });
        const status = wrapper.get("[role=status]");

        expect(status.text()).toBe("Загрузка…");
        expect(status.classes()).not.toContain("visually-hidden");
    });
});
