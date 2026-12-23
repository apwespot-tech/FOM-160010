import apiClient from './client'

export interface UnreadNotifications {
  new_requests: number
  status_changes: number
  unread_messages_by_request: Record<number, number>
  total: number
}

export const notificationsApi = {
  getUnread: (since?: string) =>
    apiClient.get<UnreadNotifications>('/notifications/unread', {
      params: since ? { since } : {}
    })
}