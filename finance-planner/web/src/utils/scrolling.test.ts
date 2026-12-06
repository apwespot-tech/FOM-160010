import { afterEach, describe, expect, it, vi } from "vitest";

import { readScrollBehavior, scrollToStartIfHidden } from "./scrolling";

function mockReducedMotion(isReduced: boolean): void {
    vi.spyOn(window, "matchMedia").mockImplementation((query: string) => ({
        matches: isReduced && query === "(prefers-reduced-motion: reduce)",
        media: query,
        onchange: null,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        addListener: vi.fn(),
        removeListener: vi.fn(),
        dispatchEvent: vi.fn(),
    }));
}

function createElementAt(top: number): HTMLElement {
    const element = document.createElement("div");

    vi.spyOn(element, "getBoundingClientRect").mockReturnValue(new DOMRect(0, top, 100, 400));
    element.scrollIntoView = vi.fn();

    return element;
}

afterEach(() => {
    vi.restoreAllMocks();
});

describe("readScrollBehavior", () => {
    it("scrolls smoothly by default", () => {
        mockReducedMotion(false);

        expect(readScrollBehavior()).toBe("smooth");
    });

    it("jumps without animation when the system asks for reduced motion", () => {
        mockReducedMotion(true);

        expect(readScrollBehavior()).toBe("auto");
    });
});

describe("scrollToStartIfHidden", () => {
    it("brings back the start of an element that went above the window", () => {
        mockReducedMotion(false);
        const element = createElementAt(-320);

        scrollToStartIfHidden(element);

        expect(element.scrollIntoView).toHaveBeenCalledWith({ behavior: "smooth", block: "start" });
    });

    it("does not move the window when the start is already visible", () => {
        mockReducedMotion(false);
        const element = createElementAt(140);

        scrollToStartIfHidden(element);

        expect(element.scrollIntoView).not.toHaveBeenCalled();
    });

    it("jumps without animation under reduced motion", () => {
        mockReducedMotion(true);
        const element = createElementAt(-40);

        scrollToStartIfHidden(element);

        expect(element.scrollIntoView).toHaveBeenCalledWith({ behavior: "auto", block: "start" });
    });
});
