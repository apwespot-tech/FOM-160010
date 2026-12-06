import type { ToastMessageOptions } from "primevue/toast";
import { useToast } from "primevue/usetoast";

import { describeError, isServerFailureWithNumber } from "../services/apiClient";

const NOTIFICATION_LIFE_MS = 6000;
const ERROR_SUMMARY = "Не получилось";

// Уведомление с номером ошибки одно на всё приложение: оно не закрывается само, и при череде сбоев новое заменяет прежнее
let numberedErrorMessage: ToastMessageOptions | null = null;

export function useNotifier() {
    const toast = useToast();

    function notifySuccess(summary: string): void {
        toast.add({ severity: "success", summary, life: NOTIFICATION_LIFE_MS });
    }

    function notifyError(error: unknown): void {
        const detail = describeError(error);

        if (!isServerFailureWithNumber(error)) {
            toast.add({ severity: "error", summary: ERROR_SUMMARY, detail, life: NOTIFICATION_LIFE_MS });

            return;
        }

        // Номер нужно успеть переписать или скопировать, поэтому срока у уведомления нет. PrimeVue находит прежнее
        // уведомление по id, который сам записал в объект при показе
        if (numberedErrorMessage !== null) {
            toast.remove(numberedErrorMessage);
        }

        numberedErrorMessage = { severity: "error", summary: ERROR_SUMMARY, detail };
        toast.add(numberedErrorMessage);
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
