import { describe, expect, it } from "vitest";

import { readBusyAriaLabel } from "./buttons";

describe("readBusyAriaLabel", () => {
    it("names the action in progress while the spinner covers the label", () => {
        expect(readBusyAriaLabel(true, "Сохранение…")).toBe("Сохранение…");
    });

    it("leaves the visible label as the name of an idle button", () => {
        expect(readBusyAriaLabel(false, "Сохранение…")).toBeUndefined();
    });
});
