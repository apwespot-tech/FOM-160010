import { describe, expect, it } from "vitest";

import { MINUS_SIGN } from "./money";
import { buildSearchText } from "./search";

describe("buildSearchText", () => {
    it("adds a variant with е, so a search typed without ё still finds the label", () => {
        expect(buildSearchText("Жильё")).toBe("Жильё Жилье");
        expect(buildSearchText("Ёлочные игрушки")).toBe("Ёлочные игрушки Елочные игрушки");
    });

    it("adds a variant with a hyphen for a minus sign", () => {
        expect(buildSearchText(`America/Sao_Paulo (UTC${MINUS_SIGN}3)`)).toBe(`America/Sao_Paulo (UTC${MINUS_SIGN}3) America/Sao_Paulo (UTC-3)`);
    });

    it("leaves a label without such letters and signs as it is", () => {
        expect(buildSearchText("Продукты")).toBe("Продукты");
    });
});
