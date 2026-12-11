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

export async function createTransfer(input: TransferInput): Promise<Transfer> {
    const requestBody: Record<string, string | number> = {
        from_account_id: input.fromAccountId,
        to_account_id: input.toAccountId,
        amount_out: input.amountOut,
        date: input.date,
        note: input.note,
    };

    // При одной валюте сумма зачисления не отправляется: сервер берёт её равной сумме списания
    if (input.amountIn !== null) {
        requestBody.amount_in = input.amountIn;
    }

    const body = await requestJson<TransferBody>(TRANSFERS_ENDPOINT, { method: "POST", body: requestBody });

    return toTransfer(body);
}

export async function deleteTransfer(transferId: number): Promise<void> {
    await requestJson<undefined>(buildTransferUrl(transferId), { method: "DELETE" });
}
