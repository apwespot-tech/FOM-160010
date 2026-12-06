import { mount } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import { afterEach, describe, expect, it, vi } from "vitest";

import TableSkeleton from "./TableSkeleton.vue";
import type { TableSkeletonColumn } from "../../types/skeletons";

const COLUMNS: TableSkeletonColumn[] = [
    { header: "Дата", lineWidths: ["5.5rem"], isWideOnly: true },
    { header: "Категория", lineWidths: ["7rem"], narrowLineWidths: ["5rem", "6rem"] },
    { header: "Сумма", lineWidths: ["6rem"], isNumeric: true },
    { header: "Включено", lineWidths: [], hasSwitch: true, isTitleHiddenOnNarrow: true },
    { header: "", lineWidths: [], buttonCount: 2 },
];

function mountTableSkeleton(rowCount: number) {
    return mount(TableSkeleton, {
        props: { columns: COLUMNS, rowCount },
        global: { plugins: [PrimeVue] },
    });
}

afterEach(() => {
    vi.restoreAllMocks();
});

describe("TableSkeleton", () => {
    it("shows the column titles of the real table and the requested number of rows", () => {
        const wrapper = mountTableSkeleton(4);
        const titles = wrapper.findAll("th").map((cell) => cell.text());

        expect(titles).toEqual(["Дата", "Категория", "Сумма", "Включено", ""]);
        expect(wrapper.findAll("tbody tr")).toHaveLength(4);
    });

    it("passes cell classes as strings, the type Column declares, so Vue does not warn", () => {
        const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);

        mountTableSkeleton(2);

        expect(warn).not.toHaveBeenCalled();
    });

    it("marks the columns that the narrow layout hides or folds", () => {
        const wrapper = mountTableSkeleton(1);
        const headerCells = wrapper.findAll("th");
        const bodyCells = wrapper.findAll("tbody td");

        expect(headerCells[0]?.classes()).toContain("table-skeleton__wide");
        expect(bodyCells[0]?.classes()).toContain("table-skeleton__wide");
        expect(bodyCells[2]?.classes()).toContain("table-skeleton__numeric");
        expect(headerCells[3]?.classes()).toContain("table-skeleton__narrow-hidden-title");
        expect(bodyCells[1]?.findAll(".table-skeleton__narrow")).toHaveLength(2);
    });

    it("draws icon placeholders on the places of row buttons and a switch where the real row has them", () => {
        const wrapper = mountTableSkeleton(3);
        const buttonGroups = wrapper.findAll(".table-skeleton__buttons");

        expect(buttonGroups).toHaveLength(3);
        expect(buttonGroups[0]?.findAll(".table-skeleton__button .p-skeleton")).toHaveLength(2);
        expect(wrapper.findAll("tbody td")[3]?.findAll(".p-skeleton")).toHaveLength(1);
    });
});
