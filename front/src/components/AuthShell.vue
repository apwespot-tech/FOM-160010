<script setup lang="ts">
import { Gauge, ShieldCheck, Wallet, Wrench } from '@lucide/vue'

import AppLogo from '@/components/AppLogo.vue'

const features = [
  {
    icon: Gauge,
    title: 'Пробег и заправки',
    text: 'Одометр с защитой от опечаток и расход топлива без лишних расчётов.',
  },
  {
    icon: Wallet,
    title: 'Расходы под контролем',
    text: 'Топливо, ремонт, страховка и другие траты — в одной понятной картине.',
  },
  {
    icon: Wrench,
    title: 'Регламенты и напоминания',
    text: 'Следующее ТО по пробегу и календарю: подскажем, что наступит раньше.',
  },
]
</script>

<template>
  <div class="auth-page">
    <section class="auth-brand">
      <div class="auth-brand-top">
        <AppLogo tone="dark" />
        <span class="auth-brand-badge"><ShieldCheck :size="14" /> Личный кабинет владельца</span>
      </div>

      <div class="auth-brand-copy">
        <span class="auth-eyebrow">Цифровой журнал владения</span>
        <h1>Вся история автомобиля — в одном месте.</h1>
        <p>
          Заправки, пробег, расходы и обслуживание собираются в наглядную картину. А регламенты
          сами напоминают, когда пора на сервис.
        </p>
      </div>

      <div class="auth-visual" aria-hidden="true">
        <div class="gauge-card">
          <div class="gauge-card-head">
            <span>Средний расход</span>
            <span class="gauge-live"><span class="gauge-live-dot" /> по истории</span>
          </div>
          <div class="gauge-wrap">
            <svg viewBox="0 0 260 150" class="gauge-svg">
              <path
                d="M 28 128 A 102 102 0 0 1 232 128"
                fill="none"
                stroke="rgba(255,255,255,.12)"
                stroke-width="16"
                stroke-linecap="round"
              />
              <path
                d="M 28 128 A 102 102 0 0 1 190 43"
                fill="none"
                stroke="#f5a524"
                stroke-width="16"
                stroke-linecap="round"
              />
              <g stroke="rgba(255,255,255,.35)" stroke-width="2.5" stroke-linecap="round">
                <line x1="50" y1="104" x2="59" y2="100" />
                <line x1="86" y1="63" x2="93" y2="70" />
                <line x1="130" y1="44" x2="130" y2="54" />
                <line x1="174" y1="63" x2="167" y2="70" />
              </g>
              <line x1="130" y1="128" x2="176" y2="66" stroke="#fbfaf7" stroke-width="5" stroke-linecap="round" />
              <circle cx="130" cy="128" r="10" fill="#fbfaf7" />
              <circle cx="130" cy="128" r="4" fill="#f5a524" />
            </svg>
            <div class="gauge-value">
              <strong>7,5</strong>
              <span>л / 100 км</span>
            </div>
          </div>
        </div>

        <div class="float-card float-card-top">
          <span class="float-icon"><Wrench :size="16" /></span>
          <div>
            <span class="float-label">Ближайшее ТО</span>
            <strong>через 12 дней</strong>
          </div>
        </div>
        <div class="float-card float-card-bottom">
          <span class="float-icon is-blue"><Wallet :size="16" /></span>
          <div>
            <span class="float-label">Расходы за месяц</span>
            <strong>15 970 ₽</strong>
          </div>
        </div>
      </div>

      <ul class="auth-features">
        <li v-for="feature in features" :key="feature.title">
          <span class="auth-feature-icon"><component :is="feature.icon" :size="18" /></span>
          <div>
            <strong>{{ feature.title }}</strong>
            <p>{{ feature.text }}</p>
          </div>
        </li>
      </ul>
    </section>

    <section class="auth-panel">
      <div class="auth-form-wrap">
        <slot />
      </div>
      <p class="auth-copyright">© {{ new Date().getFullYear() }} АвтоИстория · история владения без лишних таблиц</p>
    </section>
  </div>
</template>

<style scoped>
.auth-page {
  display: grid;
  grid-template-columns: minmax(0, 1.04fr) minmax(0, 0.96fr);
  min-height: 100vh;
  background: var(--bg);
}

.auth-brand {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 30px;
  padding: 38px clamp(28px, 4vw, 64px) 36px;
  background:
    radial-gradient(520px 360px at 10% 8%, rgba(245, 165, 36, 0.2), transparent 70%),
    radial-gradient(460px 340px at 96% 92%, rgba(59, 115, 232, 0.13), transparent 70%),
    linear-gradient(160deg, #171b21 0%, #101318 100%);
  color: #fff;
  overflow: hidden;
}

.auth-brand::after {
  content: '';
  position: absolute;
  right: -120px;
  bottom: 120px;
  width: 360px;
  height: 360px;
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 50%;
  box-shadow:
    0 0 0 48px rgba(255, 255, 255, 0.025),
    0 0 0 96px rgba(255, 255, 255, 0.018);
  pointer-events: none;
}

.auth-brand-top {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}

.auth-brand-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 11px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 999px;
  color: rgba(255, 255, 255, 0.68);
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}

.auth-brand-badge svg {
  color: var(--accent);
}

.auth-brand-copy {
  position: relative;
  z-index: 1;
  max-width: 560px;
}

.auth-eyebrow {
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 800;
  letter-spacing: 0.15em;
  text-transform: uppercase;
}

.auth-brand-copy h1 {
  margin-top: 12px;
  font-size: clamp(34px, 4.1vw, 56px);
  font-weight: 800;
  letter-spacing: -0.04em;
  line-height: 1.04;
}

.auth-brand-copy p {
  margin-top: 18px;
  max-width: 500px;
  color: rgba(255, 255, 255, 0.62);
  font-size: 15px;
  line-height: 1.65;
}

/* Gauge visual -------------------------------------------------------- */

.auth-visual {
  position: relative;
  z-index: 1;
  width: min(360px, 100%);
  margin-left: auto;
  margin-right: clamp(0px, 4vw, 46px);
  padding: 12px 0;
}

.gauge-card {
  padding: 18px 20px 12px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 24px;
  background: linear-gradient(160deg, rgba(255, 255, 255, 0.09), rgba(255, 255, 255, 0.035));
  box-shadow: 0 26px 60px rgba(0, 0, 0, 0.3);
  backdrop-filter: blur(8px);
}

.gauge-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  color: rgba(255, 255, 255, 0.72);
  font-size: 12px;
  font-weight: 700;
}

.gauge-live {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: rgba(255, 255, 255, 0.42);
  font-size: 10.5px;
}

.gauge-live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #5fe0a9;
  box-shadow: 0 0 0 3px rgba(95, 224, 169, 0.18);
}

.gauge-wrap {
  position: relative;
  margin-top: 6px;
}

.gauge-svg {
  width: 100%;
  height: auto;
}

.gauge-value {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  line-height: 1.1;
}

.gauge-value strong {
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.04em;
}

.gauge-value span {
  margin-top: 3px;
  color: rgba(255, 255, 255, 0.48);
  font-size: 11.5px;
  font-weight: 700;
}

.float-card {
  position: absolute;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 10px 13px 10px 10px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 15px;
  background: rgba(26, 31, 38, 0.92);
  box-shadow: 0 16px 34px rgba(0, 0, 0, 0.28);
  backdrop-filter: blur(8px);
}

.float-card-top {
  top: -8px;
  right: -34px;
}

.float-card-bottom {
  bottom: -10px;
  left: -42px;
}

.float-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 11px;
  background: rgba(245, 165, 36, 0.18);
  color: var(--accent);
}

.float-icon.is-blue {
  background: rgba(100, 148, 255, 0.18);
  color: #86a9ff;
}

.float-card div {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.float-label {
  color: rgba(255, 255, 255, 0.45);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.float-card strong {
  font-size: 12.5px;
  font-weight: 800;
  white-space: nowrap;
}

/* Feature list -------------------------------------------------------- */

.auth-features {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-top: auto;
}

.auth-features li {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.auth-feature-icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: rgba(255, 255, 255, 0.07);
  color: var(--accent);
}

.auth-features strong {
  font-size: 12.5px;
  font-weight: 800;
  line-height: 1.35;
}

.auth-features p {
  margin-top: 4px;
  color: rgba(255, 255, 255, 0.46);
  font-size: 11.5px;
  line-height: 1.5;
}

/* Form side ----------------------------------------------------------- */

.auth-panel {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 36px clamp(22px, 5vw, 72px) 26px;
  background:
    radial-gradient(640px 360px at 100% 0%, rgba(245, 165, 36, 0.1), transparent 70%),
    var(--bg);
}

.auth-form-wrap {
  width: min(430px, 100%);
  margin: auto 0;
}

.auth-copyright {
  margin-top: 28px;
  color: var(--muted-2);
  font-size: 11.5px;
  text-align: center;
}

@media (max-width: 1180px) {
  .auth-features {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }

  .auth-features li {
    flex-direction: row;
    align-items: flex-start;
    gap: 11px;
  }

  .auth-features p {
    display: none;
  }

  .auth-feature-icon {
    flex: 0 0 auto;
  }
}

@media (max-width: 900px) {
  .auth-page {
    display: block;
    min-height: 100vh;
  }

  .auth-brand {
    gap: 18px;
    padding: 24px 22px 26px;
  }

  .auth-brand-badge,
  .auth-visual,
  .auth-features {
    display: none;
  }

  .auth-brand-copy h1 {
    margin-top: 8px;
    font-size: 30px;
  }

  .auth-brand-copy p {
    display: none;
  }

  .auth-panel {
    justify-content: flex-start;
    padding: 28px 20px 24px;
  }

  .auth-form-wrap {
    margin: 0;
  }

  .auth-copyright {
    margin-top: 32px;
  }
}
</style>
