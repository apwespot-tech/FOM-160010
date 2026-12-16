
import { ref } from 'vue'

export const profileName = ref(
  localStorage.getItem('profile-name') || 'Мой профиль'
)
