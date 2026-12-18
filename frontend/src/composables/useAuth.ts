import { ref } from "vue";
import { api, clearStoredTokens, getStoredTokens, setStoredTokens } from "../api/client";
import type { User } from "../types/capsule";

const user = ref<User | null>(null);
const ready = ref(false);

const initPromise = (async () => {
  const { access } = getStoredTokens();
  if (!access) {
    ready.value = true;
    return;
  }
  try {
    user.value = await api.me();
  } catch {
    clearStoredTokens();
    user.value = null;
  } finally {
    ready.value = true;
  }
})();

export function useAuth() {
  async function login(username: string, password: string) {
    const tokens = await api.login(username, password);
    setStoredTokens(tokens.access, tokens.refresh);
    user.value = await api.me();
  }

  async function register(username: string, email: string, password: string) {
    const res = await api.register(username, email, password);
    setStoredTokens(res.access, res.refresh);
    user.value = res.user;
  }

  function logout() {
    clearStoredTokens();
    user.value = null;
  }

  return {
    user,
    ready,
    whenReady: () => initPromise,
    login,
    register,
    logout,
  };
}
