import { buildSearchText } from "./search";
import type { Category } from "../types/ledger";

export interface CategoryOption {
    value: number;
    label: string;
    searchText: string;
}

export function buildCategoryOption(category: Category): CategoryOption {
    return { value: category.id, label: category.name, searchText: buildSearchText(category.name) };
}
