import { afterEach, describe, expect, it, vi } from "vitest";

import { MINUS_SIGN } from "./money";
import { describeUtcOffset, listTimeZoneOptions } from "./timeZones";

const WINTER_MOMENT = new Date("2026-12-06T12:00:00Z");
const SUMMER_MOMENT = new Date("2026-07-06T12:00:00Z");

describe("describeUtcOffset", () => {
    it.each([
        ["Asia/Yekaterinburg", "UTC+5"],
        ["Asia/Kolkata", "UTC+5:30"],
        ["Europe/London", "UTC+0"],
        ["America/St_Johns", `UTC${MINUS_SIGN}3:30`],
    ])("gives %s as %s in winter", (timeZone, expected) => {
        expect(describeUtcOffset(timeZone, WINTER_MOMENT)).toBe(expected);
    });

    it("follows daylight saving time", () => {
        expect(describeUtcOffset("Europe/London", SUMMER_MOMENT)).toBe("UTC+1");
    });

    it("gives no offset for a zone the browser does not know", () => {
        expect(describeUtcOffset("Mars/Olympus_Mons", WINTER_MOMENT)).toBeNull();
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

        expect(stJohns?.label).toBe(`America/St_Johns (UTC${MINUS_SIGN}3:30)`);
        expect(stJohns?.searchText).toBe("America/St_Johns (UTC-3:30)");
    });

    it("keeps the current zone of the user even without an offset", () => {
        const options = listTimeZoneOptions("Mars/Olympus_Mons", WINTER_MOMENT);

        expect(options).toContainEqual({ value: "Mars/Olympus_Mons", label: "Mars/Olympus_Mons", searchText: "Mars/Olympus_Mons" });
    });
});
