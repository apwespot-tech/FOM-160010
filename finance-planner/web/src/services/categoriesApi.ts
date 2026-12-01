import type { Category, CategoryBody, CategoryKind } from "../types/ledger";
import { requestJson } from "./apiClient";

const CATEGORIES_ENDPOINT = "/api/categories";

interface CategoryListBody {
    items: CategoryBody[];
}

export interface CategoryInput {
    name: string;
    kind: CategoryKind;
}

function buildCategoryUrl(categoryId: number): string {
    return `${CATEGORIES_ENDPOINT}/${categoryId}`;
}

function toCategory(body: CategoryBody): Category {
    return {
        id: body.id,
        name: body.name,
        kind: body.kind,
        isCommon: body.is_common,
    };
}

export async function fetchCategories(): Promise<Category[]> {
    const body = await requestJson<CategoryListBody>(CATEGORIES_ENDPOINT);

    return body.items.map(toCategory);
}

export async function createCategory(input: CategoryInput): Promise<Category> {
    const body = await requestJson<CategoryBody>(CATEGORIES_ENDPOINT, { method: "POST", body: { name: input.name, kind: input.kind } });

    return toCategory(body);
}

export async function renameCategory(categoryId: number, name: string): Promise<Category> {
    const body = await requestJson<CategoryBody>(buildCategoryUrl(categoryId), { method: "PATCH", body: { name } });

    return toCategory(body);
}

export async function deleteCategory(categoryId: number): Promise<void> {
    await requestJson<undefined>(buildCategoryUrl(categoryId), { method: "DELETE" });
}
