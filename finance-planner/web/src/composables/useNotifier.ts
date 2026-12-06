import { useToast } from "primevue/usetoast";

import { describeError, isServerFailureWithNumber } from "../services/apiClient";

const NOTIFICATION_LIFE_MS = 6000;
const ERROR_SUMMARY = "Не получилось";

export function useNotifier() {
    const toast = useToast();

    function notifySuccess(summary: string): void {
        toast.add({ severity: "success", summary, life: NOTIFICATION_LIFE_MS });
    }

    function notifyError(error: unknown): void {
        // Уведомление с номером ошибки не закрывается само: номер нужно успеть переписать или скопировать
        const life = isServerFailureWithNumber(error) ? undefined : NOTIFICATION_LIFE_MS;

        toast.add({ severity: "error", summary: ERROR_SUMMARY, detail: describeError(error), life });
    }

    function notifyInfo(summary: string, detail: string): void {
        toast.add({ severity: "info", summary, detail, life: NOTIFICATION_LIFE_MS });
    }

    function notifyFailure(detail: string): void {
        toast.add({ severity: "error", summary: ERROR_SUMMARY, detail, life: NOTIFICATION_LIFE_MS });
    }

    return {
        notifyError,
        notifyFailure,
        notifyInfo,
        notifySuccess,
    };
}
