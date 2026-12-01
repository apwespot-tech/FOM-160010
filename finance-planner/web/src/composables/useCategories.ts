import { useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";

import { ApiError } from "../services/apiClient";
import { createCategory, deleteCategory, fetchCategories, renameCategory } from "../services/categoriesApi";
import { categoryDependentKeys, queryKeys, refreshQueries } from "../services/queryKeys";

interface CategoryRename {
    categoryId: number;
    name: string;
}

export function useCategoriesQuery() {
    return useQuery({
        queryKey: queryKeys.categories,
        queryFn: fetchCategories,
    });
}

export function useCategoryMutations() {
    const queryClient = useQueryClient();

    async function refreshCategories(): Promise<void> {
        await refreshQueries(queryClient, categoryDependentKeys);
    }

    // Ответ 404 значит, что категорию уже удалили в другой вкладке: список обновляется, как обещает docs/api.md
    async function refreshAfterMissing(error: Error): Promise<void> {
        if (error instanceof ApiError && error.code === "not_found") {
            await refreshCategories();
        }
    }

    const createMutation = useMutation({
        mutationFn: createCategory,
        onSuccess: refreshCategories,
    });

    const renameMutation = useMutation({
        mutationFn: ({ categoryId, name }: CategoryRename) => renameCategory(categoryId, name),
        onSuccess: refreshCategories,
        onError: refreshAfterMissing,
    });

    const deleteMutation = useMutation({
        mutationFn: deleteCategory,
        onSuccess: refreshCategories,
        onError: refreshAfterMissing,
    });

    return {
        createMutation,
        deleteMutation,
        renameMutation,
    };
}
