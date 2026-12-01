import { describe, expect, it } from "vitest";

import { choosePluralForm, MONTH_FORMS } from "./plurals";

describe("choosePluralForm", () => {
    it("picks the form by the last digits", () => {
        expect(choosePluralForm(1, MONTH_FORMS)).toBe("месяц");
        expect(choosePluralForm(3, MONTH_FORMS)).toBe("месяца");
        expect(choosePluralForm(7, MONTH_FORMS)).toBe("месяцев");
        expect(choosePluralForm(0, MONTH_FORMS)).toBe("месяцев");
    });

    it("treats eleven to fourteen as many", () => {
        expect(choosePluralForm(11, MONTH_FORMS)).toBe("месяцев");
        expect(choosePluralForm(14, MONTH_FORMS)).toBe("месяцев");
        expect(choosePluralForm(21, MONTH_FORMS)).toBe("месяц");
        expect(choosePluralForm(112, MONTH_FORMS)).toBe("месяцев");
    });
});
