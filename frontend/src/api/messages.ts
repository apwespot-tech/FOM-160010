import apiClient from './client'

export interface Message {
  id: number
  request_id: number
  sender_id: number
  sender_username: string
  text: string
  created_at: string
}

export interface MessageCreate {
  text: string
}

export const messagesApi = {
  send: (requestId: number, text: string) =>
    apiClient.post<Message>(`/requests/${requestId}/messages/`, { text }),

  get: (requestId: number, afterId?: number) =>
    apiClient.get<Message[]>(`/requests/${requestId}/messages/`, {
      params: afterId ? { after_id: afterId } : {}
    })
}