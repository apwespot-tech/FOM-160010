import { afterEach, describe, expect, it, vi } from "vitest";

import { MINUS_SIGN } from "./money";
import { describeUtcOffsets, listTimeZoneOptions } from "./timeZones";

const YEAR = 2026;
const WINTER_MOMENT = new Date("2026-12-06T12:00:00Z");

describe("describeUtcOffsets", () => {
    it.each([
        ["Asia/Yekaterinburg", "UTC+5"],
        ["Asia/Kolkata", "UTC+5:30"],
        ["UTC", "UTC+0"],
    ])("gives one offset for %s, where clocks are not changed", (timeZone, expected) => {
        expect(describeUtcOffsets(timeZone, YEAR)).toBe(expected);
    });

    it.each([
        ["Europe/Helsinki", "UTC+2, летом UTC+3"],
        ["Europe/London", "UTC+0, летом UTC+1"],
        ["America/St_Johns", `UTC${MINUS_SIGN}3:30, летом UTC${MINUS_SIGN}2:30`],
        ["Australia/Sydney", "UTC+10, летом UTC+11"],
    ])("gives both offsets for %s, where clocks are changed", (timeZone, expected) => {
        expect(describeUtcOffsets(timeZone, YEAR)).toBe(expected);
    });

    it("gives no offset for a zone the browser does not know", () => {
        expect(describeUtcOffsets("Mars/Olympus_Mons", YEAR)).toBeNull();
    });
});

describe("listTimeZoneOptions", () => {
    afterEach(() => {
        vi.restoreAllMocks();
    });

    // Список браузера подменяется: в Node 24 есть старое имя Europe/Kiev, а нового Europe/Kyiv нет, и так будет не всегда
    it("keeps the current time zone even when the browser does not list it", () => {
        vi.spyOn(Intl, "supportedValuesOf").mockReturnValue(["UTC", "Europe/Kiev"]);

        const values = listTimeZoneOptions("Europe/Kyiv", WINTER_MOMENT).map((option) => option.value);

        expect(values).toEqual(["Europe/Kiev", "Europe/Kyiv", "UTC"]);
    });

    it("does not repeat a time zone the browser lists", () => {
        vi.spyOn(Intl, "supportedValuesOf").mockReturnValue(["UTC", "Asia/Yekaterinburg"]);

        const values = listTimeZoneOptions("UTC", WINTER_MOMENT).map((option) => option.value);

        expect(values).toEqual(["Asia/Yekaterinburg", "UTC"]);
    });

    it("adds the offset after the zone name and keeps the name as the value", () => {
        const options = listTimeZoneOptions("Asia/Yekaterinburg", WINTER_MOMENT);
        const yekaterinburg = options.find((option) => option.value === "Asia/Yekaterinburg");

        expect(yekaterinburg?.label).toBe("Asia/Yekaterinburg (UTC+5)");
    });

    it("lets a search with a hyphen find a zone west of Greenwich", () => {
        const options = listTimeZoneOptions("America/St_Johns", WINTER_MOMENT);
        const stJohns = options.find((option) => option.value === "America/St_Johns");

        expect(stJohns?.label).toBe(`America/St_Johns (UTC${MINUS_SIGN}3:30, летом UTC${MINUS_SIGN}2:30)`);
        expect(stJohns?.searchText).toContain("America/St_Johns (UTC-3:30, летом UTC-2:30)");
    });

    it("keeps the current zone of the user even without an offset", () => {
        const options = listTimeZoneOptions("Mars/Olympus_Mons", WINTER_MOMENT);

        expect(options).toContainEqual({ value: "Mars/Olympus_Mons", label: "Mars/Olympus_Mons", searchText: "Mars/Olympus_Mons" });
    });
});
