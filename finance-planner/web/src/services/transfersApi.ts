import type { Transfer, TransferBody, TransferInput } from "../types/ledger";
import { requestJson } from "./apiClient";

const TRANSFERS_ENDPOINT = "/api/transfers";

function buildTransferUrl(transferId: number): string {
    return `${TRANSFERS_ENDPOINT}/${transferId}`;
}

function toTransfer(body: TransferBody): Transfer {
    return {
        id: body.id,
        fromAccountId: body.from_account_id,
        toAccountId: body.to_account_id,
        amountOut: body.amount_out,
        amountIn: body.amount_in,
        exchangeDifference: body.exchange_difference,
        date: body.date,
        note: body.note,
        createdAt: body.created_at,
    };
}

// Сумма зачисления не отправляется: при одной валюте сервер берёт её равной сумме списания
export async function createTransfer(input: TransferInput): Promise<Transfer> {
    const body = await requestJson<TransferBody>(TRANSFERS_ENDPOINT, {
        method: "POST",
        body: {
            from_account_id: input.fromAccountId,
            to_account_id: input.toAccountId,
            amount_out: input.amountOut,
            date: input.date,
            note: input.note,
        },
    });

    return toTransfer(body);
}

export async function deleteTransfer(transferId: number): Promise<void> {
    await requestJson<undefined>(buildTransferUrl(transferId), { method: "DELETE" });
}
