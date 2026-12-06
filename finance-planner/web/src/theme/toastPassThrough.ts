import type { ToastMessageOptions, ToastPassThroughAttributes, ToastPassThroughMethodOptions, ToastPassThroughOptions } from "primevue/toast";

interface ToastMessageProps {
    message?: ToastMessageOptions;
}

const POLITE_MESSAGE_ATTRIBUTES: ToastPassThroughAttributes = { role: "status", "aria-live": "polite" };

// PrimeVue объявляет каждое уведомление ролью alert с aria-live="assertive", и диктор прерывал чтение даже ради
// «Счёт удалён». Сбой по-прежнему прерывает, а успех и справка ждут паузы. Внутри уведомления PrimeVue передаёт
// свойства самого сообщения, хотя тип называет их свойствами Toast
function readMessageAttributes(options: ToastPassThroughMethodOptions): ToastPassThroughAttributes {
    const messageProps = options.props as ToastMessageProps;

    return messageProps.message?.severity === "error" ? {} : POLITE_MESSAGE_ATTRIBUTES;
}

export const toastPassThrough: ToastPassThroughOptions = {
    message: readMessageAttributes,
};
