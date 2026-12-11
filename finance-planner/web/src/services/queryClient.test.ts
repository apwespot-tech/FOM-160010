import { QueryClient } from "@tanstack/vue-query";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "./apiClient";
import { createQueryClient, refreshAfterLostResponse } from "./queryClient";

function createLostResponseError(): ApiError {
    return new ApiError(null, "timeout", "Ответ не пришёл", { isOutcomeUnknown: true });
}

describe("refreshAfterLostResponse", () => {
    it("refreshes the page data when a change may have been saved", () => {
        const queryClient = new QueryClient();
        const invalidateQueries = vi.spyOn(queryClient, "invalidateQueries").mockResolvedValue(undefined);

        refreshAfterLostResponse(queryClient, createLostResponseError());

        expect(invalidateQueries).toHaveBeenCalledTimes(1);
    });

    it("leaves the data alone after an answered refusal", () => {
        const queryClient = new QueryClient();
        const invalidateQueries = vi.spyOn(queryClient, "invalidateQueries").mockResolvedValue(undefined);

        refreshAfterLostResponse(queryClient, new ApiError(422, "validation_error", "Проверьте поля формы"));

        expect(invalidateQueries).not.toHaveBeenCalled();
    });
});

describe("createQueryClient", () => {
    it("refreshes the data after any change whose response was lost", async () => {
        const queryClient = createQueryClient();
        const invalidateQueries = vi.spyOn(queryClient, "invalidateQueries").mockResolvedValue(undefined);
        const lostResponseError = createLostResponseError();
        const mutation = queryClient.getMutationCache().build(queryClient, { mutationFn: () => Promise.reject(lostResponseError) });

        await expect(mutation.execute(undefined)).rejects.toBe(lostResponseError);
        expect(invalidateQueries).toHaveBeenCalledTimes(1);
    });
});
