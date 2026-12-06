import type { ApiErrorBody, FieldErrors, ValidationErrorItem } from "../types/api";
import { NON_BREAKING_SPACE } from "../utils/money";
import { readCsrfToken } from "./csrf";

const CSRF_ENDPOINT = "/api/auth/csrf";
const CSRF_HEADER_NAME = "X-CSRFToken";
const REQUEST_ID_HEADER_NAME = "X-Request-ID";
const MILLISECONDS_PER_SECOND = 1000;
const REQUEST_TIMEOUT_SECONDS = 15;
const REQUEST_TIMEOUT_MS = REQUEST_TIMEOUT_SECONDS * MILLISECONDS_PER_SECOND;
const NO_CONTENT_STATUS = 204;
const FORBIDDEN_STATUS = 403;
const FIRST_SERVER_ERROR_STATUS = 500;
const UNSAFE_METHODS: ReadonlySet<HttpMethod> = new Set(["POST", "PATCH", "DELETE"]);
// Свои тексты по-русски приходят только у этих видов ошибок, остальные Pydantic пишет по-английски (docs/api.md, раздел 2)
const PLANNER_ERROR_TYPES: ReadonlySet<string> = new Set(["planner_format", "planner_rule"]);

const TIMEOUT_TEXT_START = `Сервер не ответил за ${REQUEST_TIMEOUT_SECONDS}${NON_BREAKING_SPACE}секунд`;
const NETWORK_FAILURE_TEXT = "Нет связи с сервером. Проверьте подключение и повторите попытку";
const TIMEOUT_TEXT = `${TIMEOUT_TEXT_START}. Повторите попытку позже`;
// Ответ на изменение мог потеряться уже после записи на сервере: повтор вслепую создал бы вторую операцию или второй перевод
const OUTCOME_CHECK_TEXT = "но изменение могло сохраниться. Прежде чем повторить, проверьте список на странице";
const UNSAFE_NETWORK_FAILURE_TEXT = `Связь с сервером прервалась, ${OUTCOME_CHECK_TEXT}`;
const UNSAFE_TIMEOUT_TEXT = `${TIMEOUT_TEXT_START}, ${OUTCOME_CHECK_TEXT}`;
const TIMEOUT_ERROR_NAME = "TimeoutError";
const UNEXPECTED_RESPONSE_TEXT = "Сервер ответил неожиданно. Повторите попытку позже";
const FORM_ERRORS_TEXT = "Проверьте поля формы";
const MISSING_FIELD_TEXT = "Заполните поле";
const INVALID_FIELD_TEXT = "Проверьте значение поля";
const REQUEST_ID_LABEL = "Номер ошибки";

export type HttpMethod = "GET" | "POST" | "PATCH" | "DELETE";
export type QueryValue = string | number | null | undefined;

export interface RequestOptions {
    method?: HttpMethod;
    body?: unknown;
    query?: Record<string, QueryValue>;
    // Проверка сессии сама разбирает ответ 401 и не должна уводить на страницу входа
    isSessionProbe?: boolean;
    // Сигнал TanStack Query: запрос списка по прежним фильтрам отменяется, а не идёт до конца зря
    signal?: AbortSignal;
}

interface RequestResult {
    response: Response;
    responseBody: unknown;
}

interface ApiErrorDetails {
    fieldErrors?: FieldErrors;
    requestId?: string | null;
    isOutcomeUnknown?: boolean;
}

export class ApiError extends Error {
    readonly status: number | null;
    readonly code: string;
    readonly fieldErrors: FieldErrors;
    // Номер запроса из заголовка X-Request-ID: по нему сбой сервера находится в журнале контейнера api
    readonly requestId: string | null;
    // Изменяющий запрос ушёл, а ответ не пришёл: сервер мог успеть записать изменение
    readonly isOutcomeUnknown: boolean;

    constructor(status: number | null, code: string, message: string, details: ApiErrorDetails = {}) {
        super(message);
        this.name = "ApiError";
        this.status = status;
        this.code = code;
        this.fieldErrors = details.fieldErrors ?? {};
        this.requestId = details.requestId ?? null;
        this.isOutcomeUnknown = details.isOutcomeUnknown ?? false;
    }
}

let unauthenticatedHandler: (() => void) | null = null;
let pendingCsrfRequest: Promise<void> | null = null;

export function setUnauthenticatedHandler(handler: (() => void) | null): void {
    unauthenticatedHandler = handler;
}

function isRecord(value: unknown): value is Record<string, unknown> {
    return typeof value === "object" && value !== null;
}

function isValidationErrorItem(value: unknown): value is ValidationErrorItem {
    if (!isRecord(value)) {
        return false;
    }

    const hasLocation = Array.isArray(value.loc) && value.loc.length > 0;

    return typeof value.type === "string" && typeof value.msg === "string" && hasLocation;
}

function isApiErrorBody(value: unknown): value is ApiErrorBody {
    if (!isRecord(value)) {
        return false;
    }

    // Массив ошибок разбирается по элементам: тело другой формы показывается как неожиданный ответ, а не роняет разбор
    const hasValidDetail = typeof value.detail === "string" || (Array.isArray(value.detail) && value.detail.every(isValidationErrorItem));

    return typeof value.code === "string" && hasValidDetail;
}

export function describeFieldError(item: ValidationErrorItem): string {
    if (PLANNER_ERROR_TYPES.has(item.type)) {
        return item.msg;
    }

    if (item.type === "missing") {
        return MISSING_FIELD_TEXT;
    }

    return INVALID_FIELD_TEXT;
}

export function collectFieldErrors(items: ValidationErrorItem[]): FieldErrors {
    const fieldErrors: FieldErrors = {};

    for (const item of items) {
        const fieldName = String(item.loc.at(-1));

        if (!(fieldName in fieldErrors)) {
            fieldErrors[fieldName] = describeFieldError(item);
        }
    }

    return fieldErrors;
}

export function buildUrl(path: string, query?: Record<string, QueryValue>): string {
    const parameters = new URLSearchParams();

    for (const [name, value] of Object.entries(query ?? {})) {
        const hasValue = value !== null && value !== undefined && value !== "";

        if (hasValue) {
            parameters.append(name, String(value));
        }
    }

    const queryText = parameters.toString();

    if (queryText === "") {
        return path;
    }

    return `${path}?${queryText}`;
}

function toApiError(response: Response, body: unknown): ApiError {
    const { status } = response;
    const requestId = response.headers.get(REQUEST_ID_HEADER_NAME);

    if (!isApiErrorBody(body)) {
        return new ApiError(status, "unexpected_response", UNEXPECTED_RESPONSE_TEXT, { requestId });
    }

    if (Array.isArray(body.detail)) {
        const fieldErrors = collectFieldErrors(body.detail);

        return new ApiError(status, body.code, FORM_ERRORS_TEXT, { fieldErrors, requestId });
    }

    return new ApiError(status, body.code, body.detail, { requestId });
}

async function readJsonBody(response: Response): Promise<unknown> {
    const contentType = response.headers.get("content-type") ?? "";

    if (!contentType.includes("application/json")) {
        return undefined;
    }

    try {
        return await response.json();
    } catch {
        // Обрезанное или испорченное тело разбирается дальше как неожиданный ответ
        return undefined;
    }
}

function combineSignals(callerSignal: AbortSignal | undefined): AbortSignal {
    const timeoutSignal = AbortSignal.timeout(REQUEST_TIMEOUT_MS);

    if (callerSignal === undefined) {
        return timeoutSignal;
    }

    return AbortSignal.any([timeoutSignal, callerSignal]);
}

async function sendRequest(
    method: HttpMethod,
    url: string,
    headers: Record<string, string>,
    body: unknown,
    callerSignal?: AbortSignal,
): Promise<Response> {
    const requestBody = body === undefined ? undefined : JSON.stringify(body);

    try {
        return await fetch(url, {
            method,
            headers,
            body: requestBody,
            credentials: "same-origin",
            signal: combineSignals(callerSignal),
        });
    } catch (error) {
        // Запрос отменил сам интерфейс, например при смене фильтров: это не сбой, и отмена уходит вызывающему как есть
        if (callerSignal?.aborted === true) {
            throw error;
        }

        // Тайм-аут не значит, что связи нет: сервер мог долго искать базу, поэтому у него свой текст
        const isTimeout = error instanceof DOMException && error.name === TIMEOUT_ERROR_NAME;
        const isOutcomeUnknown = UNSAFE_METHODS.has(method);

        if (isTimeout) {
            const timeoutText = isOutcomeUnknown ? UNSAFE_TIMEOUT_TEXT : TIMEOUT_TEXT;

            throw new ApiError(null, "timeout", timeoutText, { isOutcomeUnknown });
        }

        const failureText = isOutcomeUnknown ? UNSAFE_NETWORK_FAILURE_TEXT : NETWORK_FAILURE_TEXT;

        throw new ApiError(null, "network_failed", failureText, { isOutcomeUnknown });
    }
}

async function requestCsrfCookie(): Promise<void> {
    const response = await sendRequest("GET", CSRF_ENDPOINT, { Accept: "application/json" }, undefined);

    if (!response.ok) {
        throw new ApiError(response.status, "unexpected_response", UNEXPECTED_RESPONSE_TEXT);
    }
}

export async function refreshCsrfToken(): Promise<void> {
    // Параллельные запросы ждут одну выдачу токена, а не просят его каждый сам
    if (pendingCsrfRequest === null) {
        pendingCsrfRequest = requestCsrfCookie().finally(() => {
            pendingCsrfRequest = null;
        });
    }

    await pendingCsrfRequest;
}

async function buildHeaders(method: HttpMethod, hasBody: boolean): Promise<Record<string, string>> {
    const headers: Record<string, string> = { Accept: "application/json" };

    if (hasBody) {
        headers["Content-Type"] = "application/json";
    }

    if (!UNSAFE_METHODS.has(method)) {
        return headers;
    }

    if (readCsrfToken() === null) {
        await refreshCsrfToken();
    }

    // После входа Django меняет токен, поэтому кука читается перед каждым изменяющим запросом
    headers[CSRF_HEADER_NAME] = readCsrfToken() ?? "";

    return headers;
}

async function performRequest(method: HttpMethod, url: string, options: RequestOptions): Promise<RequestResult> {
    const headers = await buildHeaders(method, options.body !== undefined);
    const response = await sendRequest(method, url, headers, options.body, options.signal);
    const responseBody = await readJsonBody(response);

    return { response, responseBody };
}

function isCsrfFailure(response: Response, responseBody: unknown): boolean {
    return response.status === FORBIDDEN_STATUS && isApiErrorBody(responseBody) && responseBody.code === "csrf_failed";
}

export async function requestJson<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const method = options.method ?? "GET";
    const url = buildUrl(path, options.query);
    let { response, responseBody } = await performRequest(method, url, options);

    if (isCsrfFailure(response, responseBody)) {
        // Токен устарел или пропал: получаем новый и повторяем запрос один раз
        await refreshCsrfToken();
        ({ response, responseBody } = await performRequest(method, url, options));
    }

    if (response.ok) {
        const isBodyMissing = responseBody === undefined && response.status !== NO_CONTENT_STATUS;

        if (isBodyMissing) {
            throw new ApiError(response.status, "unexpected_response", UNEXPECTED_RESPONSE_TEXT);
        }

        return responseBody as T;
    }

    const error = toApiError(response, responseBody);
    const shouldLeaveSession = error.code === "not_authenticated" && options.isSessionProbe !== true;

    if (shouldLeaveSession) {
        unauthenticatedHandler?.();
    }

    throw error;
}

export function describeError(error: unknown): string {
    if (!(error instanceof ApiError)) {
        return UNEXPECTED_RESPONSE_TEXT;
    }

    // Номер нужен только при сбое сервера: ошибку ввода или отказ пользователь разбирает сам, без журнала
    const isServerFailure = error.status !== null && error.status >= FIRST_SERVER_ERROR_STATUS;

    if (isServerFailure && error.requestId !== null) {
        return `${error.message}. ${REQUEST_ID_LABEL}: ${error.requestId}`;
    }

    return error.message;
}
