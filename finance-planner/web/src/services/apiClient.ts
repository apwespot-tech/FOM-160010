import type { ApiErrorBody, FieldErrors, ValidationErrorItem } from "../types/api";
import { NON_BREAKING_SPACE } from "../utils/money";
import { readCsrfToken } from "./csrf";

const CSRF_ENDPOINT = "/api/auth/csrf";
const CSRF_HEADER_NAME = "X-CSRFToken";
const REQUEST_ID_HEADER_NAME = "X-Request-ID";
const RETRY_AFTER_HEADER_NAME = "Retry-After";
const MILLISECONDS_PER_SECOND = 1000;
const SECONDS_PER_MINUTE = 60;
const REQUEST_TIMEOUT_SECONDS = 15;
const REQUEST_TIMEOUT_MS = REQUEST_TIMEOUT_SECONDS * MILLISECONDS_PER_SECOND;
const NO_CONTENT_STATUS = 204;
const FORBIDDEN_STATUS = 403;
const TOO_MANY_REQUESTS_STATUS = 429;
export const FIRST_SERVER_ERROR_STATUS = 500;
const UNSAFE_METHODS: ReadonlySet<HttpMethod> = new Set(["POST", "PATCH", "DELETE"]);
// Свои тексты по-русски приходят только у этих видов ошибок, остальные Pydantic пишет по-английски (docs/api.md, раздел 2)
const PLANNER_ERROR_TYPES: ReadonlySet<string> = new Set(["planner_format", "planner_rule"]);
// Ninja пишет в Retry-After целое число секунд
const RETRY_AFTER_PATTERN = /^[0-9]+$/;
const TIMEOUT_ERROR_NAME = "TimeoutError";

const TIMEOUT_TEXT_START = `Сервер не ответил за ${REQUEST_TIMEOUT_SECONDS}${NON_BREAKING_SPACE}секунд`;
const BROKEN_CONNECTION_TEXT_START = "Связь с сервером прервалась";
const UNEXPECTED_RESPONSE_TEXT_START = "Сервер ответил неожиданно";
const NETWORK_FAILURE_TEXT = "Нет связи с сервером. Проверьте подключение и повторите попытку";
const TIMEOUT_TEXT = `${TIMEOUT_TEXT_START}. Повторите попытку позже`;
const UNEXPECTED_RESPONSE_TEXT = `${UNEXPECTED_RESPONSE_TEXT_START}. Повторите попытку позже`;
const TOO_MANY_REQUESTS_TEXT = "Слишком много попыток";
const FORM_ERRORS_TEXT = "Проверьте поля формы";
const MISSING_FIELD_TEXT = "Заполните поле";
const INVALID_FIELD_TEXT = "Проверьте значение поля";
const REQUEST_ID_LABEL = "Номер ошибки";

// Ответ на изменение мог потеряться уже после записи на сервере, и повтор вслепую создал бы вторую операцию или второй перевод.
// Что проверить перед повтором, зависит от места: список на странице, список за окном формы или вход после регистрации
export const LOST_RESPONSE_PAGE_HINT = "но изменение могло сохраниться. Прежде чем повторить, проверьте список";
export const LOST_RESPONSE_DIALOG_HINT = "но изменение могло сохраниться. Нажмите «Отмена» и проверьте список, прежде чем повторить";
export const LOST_RESPONSE_REGISTRATION_HINT = "но регистрация могла пройти. Попробуйте войти с этим логином";

export type HttpMethod = "GET" | "POST" | "PATCH" | "DELETE";
export type QueryValue = string | number | null | undefined;

export interface RequestOptions {
    method?: HttpMethod;
    body?: unknown;
    query?: Record<string, QueryValue>;
    // Проверка сессии сама разбирает ответ 401 и не должна уводить на страницу входа
    isSessionProbe?: boolean;
    // Вход, выход и смена часового пояса повторяются без вреда: потерянный ответ для них обычный сбой связи
    isSafeToRepeat?: boolean;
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
    lostResponseStart?: string | null;
}

interface FailureTexts {
    // Начало фразы, к которому добавляется подсказка, если исход изменения неизвестен
    start: string;
    // Полный текст, если повтор ничего не испортит
    safeText: string;
}

const TIMEOUT_TEXTS: FailureTexts = { start: TIMEOUT_TEXT_START, safeText: TIMEOUT_TEXT };
const NETWORK_TEXTS: FailureTexts = { start: BROKEN_CONNECTION_TEXT_START, safeText: NETWORK_FAILURE_TEXT };
const UNEXPECTED_TEXTS: FailureTexts = { start: UNEXPECTED_RESPONSE_TEXT_START, safeText: UNEXPECTED_RESPONSE_TEXT };

export class ApiError extends Error {
    readonly status: number | null;
    readonly code: string;
    readonly fieldErrors: FieldErrors;
    // Номер запроса из заголовка X-Request-ID: по нему сбой сервера находится в журнале контейнера api
    readonly requestId: string | null;
    // Изменяющий запрос ушёл, а ответ не пришёл или не разобран: сервер мог успеть записать изменение
    readonly isOutcomeUnknown: boolean;
    // Начало текста потерянного ответа: подсказку после него выбирает место, где текст показан
    readonly lostResponseStart: string | null;

    constructor(status: number | null, code: string, message: string, details: ApiErrorDetails = {}) {
        super(message);
        this.name = "ApiError";
        this.status = status;
        this.code = code;
        this.fieldErrors = details.fieldErrors ?? {};
        this.requestId = details.requestId ?? null;
        this.isOutcomeUnknown = details.isOutcomeUnknown ?? false;
        this.lostResponseStart = details.lostResponseStart ?? null;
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

function isOutcomeUnknownFor(method: HttpMethod, options: RequestOptions): boolean {
    return UNSAFE_METHODS.has(method) && options.isSafeToRepeat !== true;
}

function buildFailure(code: string, texts: FailureTexts, isOutcomeUnknown: boolean, status: number | null = null): ApiError {
    if (!isOutcomeUnknown) {
        return new ApiError(status, code, texts.safeText);
    }

    const message = `${texts.start}, ${LOST_RESPONSE_PAGE_HINT}`;

    return new ApiError(status, code, message, { isOutcomeUnknown, lostResponseStart: texts.start });
}

export function describeWait(retryAfterSeconds: number): string {
    if (retryAfterSeconds < SECONDS_PER_MINUTE) {
        return `${retryAfterSeconds}${NON_BREAKING_SPACE}с`;
    }

    const minutes = Math.ceil(retryAfterSeconds / SECONDS_PER_MINUTE);

    return `${minutes}${NON_BREAKING_SPACE}мин`;
}

function describeTooManyRequests(response: Response): string | null {
    const retryAfterText = response.headers.get(RETRY_AFTER_HEADER_NAME) ?? "";

    if (!RETRY_AFTER_PATTERN.test(retryAfterText)) {
        return null;
    }

    const retryAfterSeconds = Math.max(Number(retryAfterText), 1);

    return `${TOO_MANY_REQUESTS_TEXT}. Повторите через ${describeWait(retryAfterSeconds)}`;
}

function toApiError(response: Response, body: unknown, canOutcomeBeUnknown: boolean): ApiError {
    const { status } = response;
    const requestId = response.headers.get(REQUEST_ID_HEADER_NAME);
    // Номер запроса ставит первый промежуточный слой Django. Ответ 5xx без номера пришёл от прокси: изменение могло дойти
    // до сервера раньше, чем оборвалась связь
    const isProxyFailure = status >= FIRST_SERVER_ERROR_STATUS && requestId === null;

    if (isProxyFailure) {
        return buildFailure("unexpected_response", UNEXPECTED_TEXTS, canOutcomeBeUnknown, status);
    }

    if (!isApiErrorBody(body)) {
        return new ApiError(status, "unexpected_response", UNEXPECTED_RESPONSE_TEXT, { requestId });
    }

    if (Array.isArray(body.detail)) {
        const fieldErrors = collectFieldErrors(body.detail);

        return new ApiError(status, body.code, FORM_ERRORS_TEXT, { fieldErrors, requestId });
    }

    const waitText = status === TOO_MANY_REQUESTS_STATUS ? describeTooManyRequests(response) : null;

    return new ApiError(status, body.code, waitText ?? body.detail, { requestId });
}

async function readJsonBody(response: Response): Promise<unknown> {
    const contentType = response.headers.get("content-type") ?? "";

    if (!contentType.includes("application/json")) {
        return undefined;
    }

    try {
        return await response.json();
    } catch (error) {
        // Испорченный JSON разбирается дальше как неожиданный ответ. Обрыв связи, тайм-аут и отмена во время чтения тела
        // уходят выше: это сбой связи, а не ответ сервера
        if (error instanceof SyntaxError) {
            return undefined;
        }

        throw error;
    }
}

export function mergeSignals(signals: AbortSignal[]): AbortSignal {
    const controller = new AbortController();

    for (const signal of signals) {
        if (signal.aborted) {
            controller.abort(signal.reason);

            break;
        }

        signal.addEventListener("abort", () => controller.abort(signal.reason), { once: true });
    }

    return controller.signal;
}

function combineSignals(callerSignal: AbortSignal | undefined): AbortSignal {
    const timeoutSignal = AbortSignal.timeout(REQUEST_TIMEOUT_MS);

    if (callerSignal === undefined) {
        return timeoutSignal;
    }

    // AbortSignal.any появился в Chrome 116, Firefox 124 и Safari 17.4. В браузере старше общий сигнал собирается вручную
    if ("any" in AbortSignal) {
        return AbortSignal.any([timeoutSignal, callerSignal]);
    }

    return mergeSignals([timeoutSignal, callerSignal]);
}

function convertTransportError(error: unknown, isOutcomeUnknown: boolean): ApiError {
    // Тайм-аут не значит, что связи нет: сервер мог долго искать базу, поэтому у него свой текст
    const isTimeout = error instanceof DOMException && error.name === TIMEOUT_ERROR_NAME;

    if (isTimeout) {
        return buildFailure("timeout", TIMEOUT_TEXTS, isOutcomeUnknown);
    }

    return buildFailure("network_failed", NETWORK_TEXTS, isOutcomeUnknown);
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
    const requestBody = options.body === undefined ? undefined : JSON.stringify(options.body);

    const requestInit: RequestInit = {
        method,
        headers,
        body: requestBody,
        credentials: "same-origin",
        signal: combineSignals(options.signal),
    };

    // Тело читается в том же блоке: связь может оборваться и после заголовков ответа
    try {
        const response = await fetch(url, requestInit);
        const responseBody = await readJsonBody(response);

        return { response, responseBody };
    } catch (error) {
        // Запрос отменил сам интерфейс, например при смене фильтров: это не сбой, и отмена уходит вызывающему как есть
        if (options.signal?.aborted === true) {
            throw error;
        }

        throw convertTransportError(error, isOutcomeUnknownFor(method, options));
    }
}

async function requestCsrfCookie(): Promise<void> {
    const { response } = await performRequest("GET", CSRF_ENDPOINT, {});

    if (!response.ok) {
        const requestId = response.headers.get(REQUEST_ID_HEADER_NAME);

        throw new ApiError(response.status, "unexpected_response", UNEXPECTED_RESPONSE_TEXT, { requestId });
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

function isCsrfFailure(response: Response, responseBody: unknown): boolean {
    return response.status === FORBIDDEN_STATUS && isApiErrorBody(responseBody) && responseBody.code === "csrf_failed";
}

export async function requestJson<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const method = options.method ?? "GET";
    const url = buildUrl(path, options.query);
    const canOutcomeBeUnknown = isOutcomeUnknownFor(method, options);
    let { response, responseBody } = await performRequest(method, url, options);

    if (isCsrfFailure(response, responseBody)) {
        // Токен устарел или пропал: получаем новый и повторяем запрос один раз
        await refreshCsrfToken();
        ({ response, responseBody } = await performRequest(method, url, options));
    }

    if (response.ok) {
        const isBodyMissing = responseBody === undefined && response.status !== NO_CONTENT_STATUS;

        // Ответ 2xx значит, что изменение записано, но тело не разобрано: данные перезапрашиваются, как при потерянном ответе
        if (isBodyMissing) {
            throw buildFailure("unexpected_response", UNEXPECTED_TEXTS, canOutcomeBeUnknown, response.status);
        }

        return responseBody as T;
    }

    const error = toApiError(response, responseBody, canOutcomeBeUnknown);
    const shouldLeaveSession = error.code === "not_authenticated" && options.isSessionProbe !== true;

    if (shouldLeaveSession) {
        unauthenticatedHandler?.();
    }

    throw error;
}

export function isServerFailureWithNumber(error: unknown): boolean {
    // Номер нужен только при сбое сервера: ошибку ввода или отказ пользователь разбирает сам, без журнала
    if (!(error instanceof ApiError) || error.requestId === null) {
        return false;
    }

    return error.status !== null && error.status >= FIRST_SERVER_ERROR_STATUS;
}

export function describeError(error: unknown, lostResponseHint: string = LOST_RESPONSE_PAGE_HINT): string {
    if (!(error instanceof ApiError)) {
        return UNEXPECTED_RESPONSE_TEXT;
    }

    if (error.isOutcomeUnknown && error.lostResponseStart !== null) {
        return `${error.lostResponseStart}, ${lostResponseHint}`;
    }

    if (isServerFailureWithNumber(error)) {
        return `${error.message}. ${REQUEST_ID_LABEL}: ${error.requestId}`;
    }

    return error.message;
}
