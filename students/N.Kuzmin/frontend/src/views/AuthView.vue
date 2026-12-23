<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, Eye, EyeOff, LoaderCircle } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { setSession } from '../session'
import BrandLogo from '../components/BrandLogo.vue'

const route = useRoute()
const router = useRouter()
const mode = ref<'login' | 'register'>('login')
const registering = computed(() => mode.value === 'register')
const email = ref('')
const password = ref('')
const showPassword = ref(false)
const submitting = ref(false)
const error = ref('')

function switchMode(value: 'login' | 'register') {
  mode.value = value
  password.value = ''
  showPassword.value = false
  error.value = ''
}

async function submit() {
  submitting.value = true
  error.value = ''
  try {
    const result = await api.authenticate(mode.value, email.value.trim(), password.value)
    setSession(result)
    const next = route.query.next
    const destination = typeof next === 'string' && next.startsWith('/') && !next.startsWith('//')
      && router.resolve(next).name !== 'auth' ? next : { name: 'week' }
    await router.replace(destination)
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="auth-layout">
    <section class="auth-picture" aria-label="Кладовая, планировщик питания">
      <div class="auth-picture-content">
        <BrandLogo />
        <div class="auth-story">
          <h1>На кухне всё<br />по плану.</h1>
          <p>Планируйте меню, готовьте любимое и покупайте ровно столько, сколько нужно.</p>
          <ul class="auth-benefits">
            <li>Список покупок за минуту</li>
            <li>Учёт запасов дома</li>
            <li>Бюджет под контролем</li>
          </ul>
        </div>
      </div>
    </section>
    <section class="auth-form-area" aria-labelledby="auth-title">
      <div class="auth-form-card">
        <BrandLogo />
        <div class="auth-switch" role="group" aria-label="Вход и регистрация">
          <button type="button" :aria-pressed="!registering" :disabled="submitting" @click="switchMode('login')">Вход</button>
          <button type="button" :aria-pressed="registering" :disabled="submitting" @click="switchMode('register')">Регистрация</button>
        </div>
        <h2 id="auth-title">{{ registering ? 'Создайте аккаунт' : 'С возвращением' }}</h2>
        <p class="muted auth-hint">{{ registering ? 'После регистрации в каталоге будут рецепты для первой недели.' : 'Войдите, чтобы продолжить планирование.' }}</p>
        <form class="form-stack" @submit.prevent="submit">
          <label class="field">
            <span>Электронная почта</span>
            <input v-model="email" type="email" name="email" autocomplete="email" placeholder="name@example.com" maxlength="254" required :disabled="submitting" />
          </label>
          <div class="field">
            <label for="auth-password">Пароль</label>
            <span class="password-field">
              <input id="auth-password" v-model="password" :type="showPassword ? 'text' : 'password'" name="password" :autocomplete="registering ? 'new-password' : 'current-password'" placeholder="Введите пароль" :minlength="registering ? 8 : undefined" :aria-describedby="registering ? 'password-hint' : undefined" maxlength="128" required :disabled="submitting" />
              <button type="button" class="icon-button" :aria-label="showPassword ? 'Скрыть пароль' : 'Показать пароль'" @click="showPassword = !showPassword">
                <EyeOff v-if="showPassword" :size="19" /><Eye v-else :size="19" />
              </button>
            </span>
            <small v-if="registering" id="password-hint" class="muted">Минимум 8 символов. Пароль понадобится для входа с любого устройства.</small>
          </div>
          <p v-if="error" class="error-message" role="alert">{{ error }}</p>
          <button type="submit" class="button primary auth-submit" :disabled="submitting">
            {{ registering ? 'Создать аккаунт' : 'Войти' }}
            <LoaderCircle v-if="submitting" :size="18" class="spinner" /><ArrowRight v-else :size="18" />
          </button>
        </form>
      </div>
    </section>
  </main>
</template>
