import { afterEach, describe, expect, it, vi } from "vitest";

import {
    ApiError,
    buildUrl,
    collectFieldErrors,
    describeError,
    describeWait,
    isServerFailureWithNumber,
    LOST_RESPONSE_DIALOG_HINT,
    LOST_RESPONSE_REGISTRATION_HINT,
    mergeSignals,
    requestJson,
    setUnauthenticatedHandler,
} from "./apiClient";
import { CSRF_COOKIE_NAME } from "./csrf";
import { NON_BREAKING_SPACE } from "../utils/money";

function createJsonResponse(status: number, body: unknown): Response {
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function readHeader(init: RequestInit | undefined, name: string): string | null {
    return new Headers(init?.headers).get(name);
}

// Ответ, у которого заголовки пришли, а чтение тела оборвалось
function createBrokenBodyResponse(bodyError: Error): Response {
    const headers = new Headers({ "Content-Type": "application/json", "X-Request-ID": "5c1d" });

    return { ok: true, status: 201, headers, json: () => Promise.reject(bodyError) } as unknown as Response;
}

afterEach(() => {
    vi.unstubAllGlobals();
    setUnauthenticatedHandler(null);
    document.cookie = `${CSRF_COOKIE_NAME}=; expires=Thu, 01 Jan 1970 00:00:00 GMT`;
});

describe("collectFieldErrors", () => {
    it("keeps planner messages and replaces the English ones", () => {
        const fieldErrors = collectFieldErrors([
            { type: "planner_rule", loc: ["body", "payload", "account_id"], msg: "Счёт в архиве" },
            { type: "missing", loc: ["body", "payload", "amount"], msg: "Field required" },
            { type: "string_too_long", loc: ["body", "payload", "note"], msg: "String should have at most 255 characters" },
        ]);

        expect(fieldErrors).toEqual({
            account_id: "Счёт в архиве",
            amount: "Заполните поле",
            note: "Проверьте значение поля",
        });
    });

    it("shows the first error of a field", () => {
        const fieldErrors = collectFieldErrors([
            { type: "planner_format", loc: ["body", "payload", "amount"], msg: "Сумма записывается строкой вида 1250.50" },
            { type: "greater_than", loc: ["body", "payload", "amount"], msg: "Input should be greater than 0" },
        ]);

        expect(fieldErrors).toEqual({ amount: "Сумма записывается строкой вида 1250.50" });
    });
});

describe("buildUrl", () => {
    it("skips empty query values", () => {
        expect(buildUrl("/api/operations", { page: 2, kind: "", account_id: null, category_id: undefined })).toBe("/api/operations?page=2");
    });

    it("returns the path without a query", () => {
        expect(buildUrl("/api/accounts")).toBe("/api/accounts");
    });
});

describe("requestJson", () => {
    it("sends the CSRF token with an unsafe request", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=first-token`;
        const fetchMock = vi.fn().mockResolvedValue(createJsonResponse(201, { id: 1 }));
        vi.stubGlobal("fetch", fetchMock);

        const body = await requestJson<{ id: number }>("/api/accounts", { method: "POST", body: { name: "Карта" } });
        const [, init] = fetchMock.mock.calls[0];

        expect(body).toEqual({ id: 1 });
        expect(readHeader(init, "X-CSRFToken")).toBe("first-token");
        expect(init.credentials).toBe("same-origin");
    });

    it("asks for a CSRF token first when the cookie is missing", async () => {
        const fetchMock = vi.fn()
            .mockImplementationOnce(async () => {
                document.cookie = `${CSRF_COOKIE_NAME}=issued-token`;

                return new Response(null, { status: 204 });
            })
            .mockResolvedValueOnce(createJsonResponse(201, { id: 3 }));

        vi.stubGlobal("fetch", fetchMock);
        await requestJson("/api/accounts", { method: "POST", body: { name: "Наличные" } });
        const [, postInit] = fetchMock.mock.calls[1];

        expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/csrf");
        expect(readHeader(postInit, "X-CSRFToken")).toBe("issued-token");
    });

    it("sends a safe request without the CSRF header", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=some-token`;
        const fetchMock = vi.fn().mockResolvedValue(createJsonResponse(200, { items: [] }));
        vi.stubGlobal("fetch", fetchMock);

        await requestJson("/api/accounts");
        const [, init] = fetchMock.mock.calls[0];

        expect(fetchMock).toHaveBeenCalledTimes(1);
        expect(readHeader(init, "X-CSRFToken")).toBeNull();
    });

    it("gets a new token and repeats the request once after csrf_failed", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=stale-token`;

        const fetchMock = vi.fn()
            .mockResolvedValueOnce(createJsonResponse(403, { code: "csrf_failed", detail: "Нет токена CSRF или он устарел" }))
            .mockImplementationOnce(async () => {
                document.cookie = `${CSRF_COOKIE_NAME}=fresh-token`;

                return new Response(null, { status: 204 });
            })
            .mockResolvedValueOnce(new Response(null, { status: 204 }));

        vi.stubGlobal("fetch", fetchMock);
        await requestJson<undefined>("/api/auth/logout", { method: "POST" });
        const [, retriedInit] = fetchMock.mock.calls[2];

        expect(fetchMock).toHaveBeenCalledTimes(3);
        expect(fetchMock.mock.calls[1][0]).toBe("/api/auth/csrf");
        expect(readHeader(retriedInit, "X-CSRFToken")).toBe("fresh-token");
    });

    it("gives up after a second csrf_failed instead of repeating again", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=stale-token`;
        const csrfFailure = { code: "csrf_failed", detail: "Нет токена CSRF или он устарел" };

        const fetchMock = vi.fn()
            .mockResolvedValueOnce(createJsonResponse(403, csrfFailure))
            .mockResolvedValueOnce(new Response(null, { status: 204 }))
            .mockResolvedValueOnce(createJsonResponse(403, csrfFailure));

        vi.stubGlobal("fetch", fetchMock);
        const request = requestJson("/api/auth/logout", { method: "POST" });

        await expect(request).rejects.toMatchObject({ status: 403, code: "csrf_failed" });
        expect(fetchMock).toHaveBeenCalledTimes(3);
    });

    it("turns a validation error into field errors", async () => {
        const errorBody = {
            code: "validation_error",
            detail: [{ type: "planner_rule", loc: ["body", "payload", "date"], msg: "Дата не может быть позже сегодняшнего дня" }],
        };

        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(createJsonResponse(422, errorBody)));
        const request = requestJson("/api/operations", { method: "GET" });

        await expect(request).rejects.toMatchObject({
            status: 422,
            code: "validation_error",
            fieldErrors: { date: "Дата не может быть позже сегодняшнего дня" },
        });
    });

    it("reports a missing session to the handler", async () => {
        const unauthenticatedHandler = vi.fn();
        setUnauthenticatedHandler(unauthenticatedHandler);
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(createJsonResponse(401, { code: "not_authenticated", detail: "Требуется вход" })));

        await expect(requestJson("/api/accounts")).rejects.toBeInstanceOf(ApiError);
        expect(unauthenticatedHandler).toHaveBeenCalledTimes(1);
    });

    it("leaves a session probe to its caller", async () => {
        const unauthenticatedHandler = vi.fn();
        setUnauthenticatedHandler(unauthenticatedHandler);
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(createJsonResponse(401, { code: "not_authenticated", detail: "Требуется вход" })));

        await expect(requestJson("/api/auth/me", { isSessionProbe: true })).rejects.toMatchObject({ code: "not_authenticated" });
        expect(unauthenticatedHandler).not.toHaveBeenCalled();
    });

    it("treats a response that is not JSON as a general failure", async () => {
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>Bad gateway</html>", { status: 502 })));

        await expect(requestJson("/api/accounts")).rejects.toMatchObject({ status: 502, code: "unexpected_response" });
    });

    it("tells a timeout apart from a lost connection", async () => {
        const timeoutError = new DOMException("The operation timed out", "TimeoutError");
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(timeoutError));

        const expectedMessage = `Сервер не ответил за 15${NON_BREAKING_SPACE}секунд. Повторите попытку позже`;

        await expect(requestJson("/api/accounts")).rejects.toMatchObject({ status: null, code: "timeout", message: expectedMessage });
    });

    it("treats a lost connection as a network failure", async () => {
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

        await expect(requestJson("/api/accounts")).rejects.toMatchObject({ status: null, code: "network_failed", isOutcomeUnknown: false });
    });

    it("warns that a change may be saved when its response times out", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=some-token`;
        const timeoutError = new DOMException("The operation timed out", "TimeoutError");
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(timeoutError));

        const request = requestJson("/api/operations", { method: "POST", body: { amount: "100.00" } });
        const timeoutPart = `Сервер не ответил за 15${NON_BREAKING_SPACE}секунд`;
        const expectedMessage = `${timeoutPart}, но изменение могло сохраниться. Прежде чем повторить, проверьте список`;

        await expect(request).rejects.toMatchObject({ code: "timeout", isOutcomeUnknown: true, message: expectedMessage });
    });

    it("warns that a change may be saved when the connection breaks", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=some-token`;
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

        const request = requestJson("/api/transfers", { method: "POST", body: { amount_out: "100.00" } });

        await expect(request).rejects.toMatchObject({ code: "network_failed", isOutcomeUnknown: true });
    });

    it("treats a lost response to a login as an ordinary failure", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=some-token`;
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

        const request = requestJson("/api/auth/login", { method: "POST", body: {}, isSafeToRepeat: true });
        const expectedMessage = "Нет связи с сервером. Проверьте подключение и повторите попытку";

        await expect(request).rejects.toMatchObject({ code: "network_failed", isOutcomeUnknown: false, message: expectedMessage });
    });

    it("warns that a change may be saved when its body breaks after the headers", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=some-token`;
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(createBrokenBodyResponse(new TypeError("network error"))));

        const request = requestJson("/api/operations", { method: "POST", body: { amount: "100.00" } });

        await expect(request).rejects.toMatchObject({ code: "network_failed", isOutcomeUnknown: true });
    });

    it("warns that a change may be saved when a successful answer cannot be read", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=some-token`;
        const brokenJson = new Response("{\"id\": ", { status: 201, headers: { "Content-Type": "application/json" } });
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(brokenJson));

        const request = requestJson("/api/operations", { method: "POST", body: { amount: "100.00" } });

        await expect(request).rejects.toMatchObject({ status: 201, code: "unexpected_response", isOutcomeUnknown: true });
    });

    it("warns that a change may be saved when the proxy answers instead of the server", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=some-token`;
        const proxyFailure = () => new Response("Internal Server Error", { status: 500, headers: { "Content-Type": "text/plain" } });
        vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => proxyFailure()));

        const changeRequest = requestJson("/api/transfers", { method: "POST", body: { amount_out: "100.00" } });
        const listRequest = requestJson("/api/transfers");

        await expect(changeRequest).rejects.toMatchObject({ status: 500, isOutcomeUnknown: true });
        await expect(listRequest).rejects.toMatchObject({ status: 500, isOutcomeUnknown: false });
    });

    it("says when to try again after too many attempts", async () => {
        document.cookie = `${CSRF_COOKIE_NAME}=some-token`;
        const body = JSON.stringify({ code: "too_many_requests", detail: "Слишком много запросов. Повторите позже" });
        const headers = { "Content-Type": "application/json", "Retry-After": "42", "X-Request-ID": "9a7f" };
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body, { status: 429, headers })));

        const request = requestJson("/api/auth/login", { method: "POST", body: {}, isSafeToRepeat: true });
        const expectedMessage = `Слишком много попыток. Повторите через 42${NON_BREAKING_SPACE}с`;

        await expect(request).rejects.toMatchObject({ status: 429, code: "too_many_requests", message: expectedMessage });
    });

    it("keeps the request number when the CSRF token cannot be issued", async () => {
        const headers = { "Content-Type": "application/json", "X-Request-ID": "77aa" };
        const failure = new Response(JSON.stringify({ code: "internal_error", detail: "Сбой" }), { status: 500, headers });
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(failure));

        const request = requestJson("/api/accounts", { method: "POST", body: {} });

        await expect(request).rejects.toMatchObject({ status: 500, requestId: "77aa" });
    });

    it("passes a cancellation during the body read through unchanged", async () => {
        // Заголовки уже пришли, и отмена случается, пока читается тело
        const controller = new AbortController();
        const abortError = new DOMException("The operation was aborted", "AbortError");
        const headers = new Headers({ "Content-Type": "application/json" });

        const readBodyAndAbort = (): Promise<unknown> => {
            controller.abort();

            return Promise.reject(abortError);
        };

        const response = { ok: true, status: 200, headers, json: readBodyAndAbort } as unknown as Response;
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));

        await expect(requestJson("/api/operations", { signal: controller.signal })).rejects.toBe(abortError);
    });

    it("passes a cancellation from the caller through unchanged", async () => {
        const controller = new AbortController();
        const abortError = new DOMException("The operation was aborted", "AbortError");
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(abortError));
        controller.abort();

        await expect(requestJson("/api/operations", { signal: controller.signal })).rejects.toBe(abortError);
    });
});

describe("describeError", () => {
    async function readFailure(status: number, body: unknown): Promise<unknown> {
        const headers = { "Content-Type": "application/json", "X-Request-ID": "0b8e5d4c-3f2a" };
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status, headers })));

        return requestJson("/api/accounts").catch((error: unknown) => error);
    }

    it("adds the request number to a server failure", async () => {
        const error = await readFailure(500, { code: "internal_error", detail: "Внутренняя ошибка сервера", request_id: "0b8e5d4c-3f2a" });

        expect(describeError(error)).toBe("Внутренняя ошибка сервера. Номер ошибки: 0b8e5d4c-3f2a");
    });

    it("leaves the number out of a refusal the user can fix", async () => {
        const error = await readFailure(404, { code: "not_found", detail: "Объект не найден" });

        expect(describeError(error)).toBe("Объект не найден");
    });

    it("asks to close the form before checking the list", () => {
        const error = new ApiError(null, "network_failed", "Связь с сервером прервалась", {
            isOutcomeUnknown: true,
            lostResponseStart: "Связь с сервером прервалась",
        });

        const expectedHint = "но изменение могло сохраниться. Нажмите «Отмена» и проверьте список, прежде чем повторить";

        expect(describeError(error, LOST_RESPONSE_DIALOG_HINT)).toBe(`Связь с сервером прервалась, ${expectedHint}`);
    });

    it("suggests signing in after a lost registration response", () => {
        const error = new ApiError(null, "timeout", "Сервер не ответил", { isOutcomeUnknown: true, lostResponseStart: "Сервер не ответил" });

        const expectedText = "Сервер не ответил, но регистрация могла пройти. Попробуйте войти с этим логином";

        expect(describeError(error, LOST_RESPONSE_REGISTRATION_HINT)).toBe(expectedText);
    });

    it("keeps a numbered failure apart from other errors", () => {
        const numberedFailure = new ApiError(500, "internal_error", "Сбой", { requestId: "0b8e" });
        const refusal = new ApiError(404, "not_found", "Объект не найден", { requestId: "0b8f" });
        const proxyFailure = new ApiError(502, "unexpected_response", "Сервер ответил неожиданно");

        expect(isServerFailureWithNumber(numberedFailure)).toBe(true);
        expect(isServerFailureWithNumber(refusal)).toBe(false);
        expect(isServerFailureWithNumber(proxyFailure)).toBe(false);
    });

    it("describes an unknown error as an unexpected answer", () => {
        expect(describeError(new Error("Сбой"))).toBe("Сервер ответил неожиданно. Повторите попытку позже");
    });
});

describe("describeWait", () => {
    it("counts seconds under a minute and whole minutes above it", () => {
        expect(describeWait(59)).toBe(`59${NON_BREAKING_SPACE}с`);
        expect(describeWait(60)).toBe(`1${NON_BREAKING_SPACE}мин`);
        expect(describeWait(3599)).toBe(`60${NON_BREAKING_SPACE}мин`);
    });
});

describe("mergeSignals", () => {
    it("aborts the merged signal with the reason of the first aborted one", () => {
        const timeoutController = new AbortController();
        const callerController = new AbortController();
        const mergedSignal = mergeSignals([timeoutController.signal, callerController.signal]);

        callerController.abort("фильтры сменились");

        expect(mergedSignal.aborted).toBe(true);
        expect(mergedSignal.reason).toBe("фильтры сменились");
    });

    it("starts aborted when one of the signals already is", () => {
        const mergedSignal = mergeSignals([AbortSignal.abort("уже отменён"), new AbortController().signal]);

        expect(mergedSignal.aborted).toBe(true);
    });
});
