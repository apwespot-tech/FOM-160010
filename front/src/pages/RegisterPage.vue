<script setup lang="ts">
import { CircleAlert, Eye, EyeOff, LockKeyhole, Mail, UserRound } from '@lucide/vue'
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { ApiError, getErrorMessage } from '@/api/client'
import AuthShell from '@/components/AuthShell.vue'
import { useAuthStore } from '@/stores/auth'
import { useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const cars = useCarsStore()
const ui = useUiStore()

const displayName = ref('')
const email = ref('')
const password = ref('')
const passwordRepeat = ref('')
const showPassword = ref(false)
const submitting = ref(false)
const formError = ref('')
const errors = reactive<Record<string, string>>({})

const loginLink = computed(() => ({
  name: 'login',
  query:
    typeof route.query.redirect === 'string' ? { redirect: route.query.redirect } : {},
}))

function clearErrors(): void {
  formError.value = ''
  for (const key of Object.keys(errors)) delete errors[key]
}

async function submit(): Promise<void> {
  clearErrors()
  if (displayName.value.trim().length < 2) errors.display_name = 'Укажите имя (минимум 2 символа)'
  if (!email.value.trim()) errors.email = 'Укажите email'
  else if (!/^\S+@\S+\.\S+$/.test(email.value.trim())) errors.email = 'Проверьте формат email'
  if (password.value.length < 8) errors.password = 'Пароль должен содержать минимум 8 символов'
  if (passwordRepeat.value !== password.value) errors.password_repeat = 'Пароли не совпадают'
  if (Object.keys(errors).length > 0) return

  submitting.value = true
  try {
    await auth.register(email.value.trim(), password.value, displayName.value.trim())
    cars.reset()
    ui.success('Аккаунт создан', 'Добавьте первый автомобиль в гараж — и начнём вести историю.')
    const redirect = route.query.redirect
    const target = typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')
      ? redirect
      : '/garage'
    await router.push(target)
  } catch (error) {
    if (error instanceof ApiError) {
      formError.value = error.message
      Object.assign(errors, error.fieldErrors)
    } else {
      formError.value = getErrorMessage(error)
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <AuthShell>
    <div class="auth-form">
      <span class="eyebrow">Новый аккаунт</span>
      <h2 class="auth-title">Начните вести историю</h2>
      <p class="auth-subtitle">
        Один аккаунт — все ваши автомобили. Добавляйте записи в удобном темпе, данные никуда не
        денутся.
      </p>

      <form class="auth-fields" novalidate @submit.prevent="submit">
        <div class="field">
          <label class="field-label" for="register-name">Как к вам обращаться</label>
          <div class="input-icon">
            <UserRound :size="17" />
            <input
              id="register-name"
              v-model="displayName"
              class="input"
              :class="{ 'has-error': errors.display_name }"
              type="text"
              name="name"
              autocomplete="name"
              placeholder="Например, Алексей"
            />
          </div>
          <span v-if="errors.display_name" class="field-error">{{ errors.display_name }}</span>
        </div>

        <div class="field">
          <label class="field-label" for="register-email">Email</label>
          <div class="input-icon">
            <Mail :size="17" />
            <input
              id="register-email"
              v-model="email"
              class="input"
              :class="{ 'has-error': errors.email }"
              type="email"
              name="email"
              autocomplete="email"
              placeholder="you@example.com"
            />
          </div>
          <span v-if="errors.email" class="field-error">{{ errors.email }}</span>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field-label" for="register-password">Пароль</label>
            <div class="input-icon">
              <LockKeyhole :size="17" />
              <input
                id="register-password"
                v-model="password"
                class="input"
                :class="{ 'has-error': errors.password }"
                :type="showPassword ? 'text' : 'password'"
                name="new-password"
                autocomplete="new-password"
                placeholder="Минимум 8 символов"
              />
              <button
                type="button"
                class="input-icon-btn"
                :aria-label="showPassword ? 'Скрыть пароль' : 'Показать пароль'"
                @click="showPassword = !showPassword"
              >
                <EyeOff v-if="showPassword" :size="17" />
                <Eye v-else :size="17" />
              </button>
            </div>
            <span v-if="errors.password" class="field-error">{{ errors.password }}</span>
          </div>

          <div class="field">
            <label class="field-label" for="register-repeat">Повторите пароль</label>
            <div class="input-icon">
              <LockKeyhole :size="17" />
              <input
                id="register-repeat"
                v-model="passwordRepeat"
                class="input"
                :class="{ 'has-error': errors.password_repeat }"
                :type="showPassword ? 'text' : 'password'"
                name="repeat-password"
                autocomplete="new-password"
                placeholder="Ещё раз"
              />
            </div>
            <span v-if="errors.password_repeat" class="field-error">{{ errors.password_repeat }}</span>
          </div>
        </div>

        <div v-if="formError" class="form-error" role="alert">
          <CircleAlert :size="17" />
          <span>{{ formError }}</span>
        </div>

        <button type="submit" class="btn btn-primary btn-lg btn-block auth-submit" :disabled="submitting">
          {{ submitting ? 'Создаём аккаунт…' : 'Создать аккаунт' }}
        </button>
      </form>

      <p class="auth-alt">
        Уже есть аккаунт?
        <RouterLink :to="loginLink" class="link">Войти</RouterLink>
      </p>
    </div>
  </AuthShell>
</template>

<style scoped>
.auth-form {
  padding: 34px 34px 30px;
  border: 1px solid rgba(21, 24, 28, 0.06);
  border-radius: 26px;
  background: var(--surface);
  box-shadow: var(--shadow);
}

.auth-title {
  margin-top: 8px;
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.035em;
  line-height: 1.1;
}

.auth-subtitle {
  margin-top: 8px;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.55;
}

.auth-fields {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 24px;
}

.input-icon {
  position: relative;
  display: flex;
  align-items: center;
}

.input-icon > svg {
  position: absolute;
  left: 14px;
  color: var(--muted-2);
  pointer-events: none;
}

.input-icon .input {
  padding-left: 42px;
  padding-right: 42px;
}

.input-icon-btn {
  position: absolute;
  right: 5px;
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: none;
  border-radius: 9px;
  background: transparent;
  color: var(--muted);
}

.input-icon-btn:hover {
  background: #f2efe9;
  color: var(--ink);
}

.auth-submit {
  margin-top: 4px;
}

.auth-alt {
  margin-top: 22px;
  color: var(--muted);
  font-size: 13.5px;
  text-align: center;
}

@media (max-width: 480px) {
  .auth-form {
    padding: 26px 20px 22px;
    border-radius: 22px;
  }

  .auth-title {
    font-size: 27px;
  }

  .auth-fields .form-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
