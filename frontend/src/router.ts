import { createRouter, createWebHistory } from "vue-router";
import { useAuth } from "./composables/useAuth";
import LoginPage from "./pages/LoginPage.vue";
import RegisterPage from "./pages/RegisterPage.vue";
import CapsuleListPage from "./pages/CapsuleListPage.vue";
import CapsuleFormPage from "./pages/CapsuleFormPage.vue";
import CapsuleDetailPage from "./pages/CapsuleDetailPage.vue";

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", redirect: "/capsules" },
    { path: "/login", name: "login", component: LoginPage, meta: { guest: true } },
    { path: "/register", name: "register", component: RegisterPage, meta: { guest: true } },
    { path: "/capsules", name: "capsules", component: CapsuleListPage, meta: { requiresAuth: true } },
    { path: "/capsules/new", name: "capsule-new", component: CapsuleFormPage, meta: { requiresAuth: true } },
    {
      path: "/capsules/:id/edit",
      name: "capsule-edit",
      component: CapsuleFormPage,
      meta: { requiresAuth: true },
    },
    {
      path: "/capsules/:id",
      name: "capsule-detail",
      component: CapsuleDetailPage,
      meta: { requiresAuth: true },
    },
  ],
});

router.beforeEach(async (to) => {
  const { whenReady, user } = useAuth();
  await whenReady();
  if (to.meta.requiresAuth && !user.value) {
    return { name: "login" };
  }
  if (to.meta.guest && user.value) {
    return { name: "capsules" };
  }
  return true;
});
