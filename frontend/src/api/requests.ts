import apiClient from './client'

export interface BookRequest {
  id: number
  book_id: number
  requester_id: number
  status: string
  created_at: string
  updated_at: string
}

export const requestsApi = {
  create: (book_id: number) =>
    apiClient.post<BookRequest>('/requests/', { book_id }),

  my: () =>
    apiClient.get<BookRequest[]>('/requests/my'),

  received: () =>
    apiClient.get<BookRequest[]>('/requests/received'),

  approve: (id: number) =>
    apiClient.post<BookRequest>(`/requests/${id}/approve`),

  reject: (id: number) =>
    apiClient.post<BookRequest>(`/requests/${id}/reject`),

  returnBook: (id: number) =>
    apiClient.post<BookRequest>(`/requests/${id}/return`)
}