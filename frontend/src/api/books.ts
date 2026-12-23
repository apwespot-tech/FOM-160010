import apiClient from './client'

export interface Book {
  id: number
  title: string
  author: string
  genre: string
  description?: string
  cover_url?: string
  is_available: boolean
  owner_id: number
  created_at: string
}

export interface BookCreate {
  title: string
  author: string
  genre: string
  description?: string
  cover_url?: string
}

export interface BookUpdate {
  title?: string
  author?: string
  genre?: string
  description?: string
  cover_url?: string
  is_available?: boolean
}

export interface UploadResponse {
  url: string
}

export const booksApi = {
  list: (params?: {
    search?: string
    genre?: string
    available_only?: boolean
    exclude_owner?: boolean
  }) =>
    apiClient.get<Book[]>('/books/', { params }),

  getById: (id: number) =>
    apiClient.get<Book>(`/books/${id}`),

  create: (data: BookCreate) =>
    apiClient.post<Book>('/books/', data),

  update: (id: number, data: BookUpdate) =>
    apiClient.put<Book>(`/books/${id}`, data),

  delete: (id: number) =>
    apiClient.delete(`/books/${id}`),

  uploadCover: (file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return apiClient.post<UploadResponse>('/upload/cover/', formData)
  }
}