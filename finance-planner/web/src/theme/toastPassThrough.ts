import type { ToastMessageOptions, ToastPassThroughAttributes, ToastPassThroughMethodOptions, ToastPassThroughOptions } from "primevue/toast";

interface ToastMessageProps {
    message?: ToastMessageOptions;
}

// Корень Toast стоит на странице всегда и служит вежливой живой областью: уведомление, вставленное в неё, диктор читает
// в паузе. Отдельная роль status у каждого уведомления не годилась: область, вставленная сразу с текстом, может
// прозвучать не у всех дикторов
const POLITE_REGION_ATTRIBUTES: ToastPassThroughAttributes = { "aria-live": "polite" };
const QUIET_MESSAGE_ATTRIBUTES: ToastPassThroughAttributes = { role: undefined, "aria-live": undefined };

// PrimeVue объявляет каждое уведомление ролью alert с aria-live="assertive", и диктор прерывал чтение даже ради
// «Счёт удалён». Сбой по-прежнему прерывает, а успех и справку объявляет область вокруг. Внутри уведомления PrimeVue
// передаёт свойства самого сообщения, хотя тип называет их свойствами Toast
function readMessageAttributes(options: ToastPassThroughMethodOptions): ToastPassThroughAttributes {
    const messageProps = options.props as ToastMessageProps;

    return messageProps.message?.severity === "error" ? {} : QUIET_MESSAGE_ATTRIBUTES;
}

export const toastPassThrough: ToastPassThroughOptions = {
    root: POLITE_REGION_ATTRIBUTES,
    message: readMessageAttributes,
};
