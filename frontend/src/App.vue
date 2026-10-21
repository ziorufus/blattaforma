<template>
  <NavBar v-if="auth.isAuthenticated && auth.user" />
  <main class="container-xxl py-4">
    <router-view />
  </main>
  <ToastContainer />
</template>

<script setup>
import NavBar from './components/NavBar.vue'
import ToastContainer from './components/ToastContainer.vue'
import { watchEffect } from 'vue'
import { useAuthStore } from './stores/auth'
import { useConfigStore } from './stores/config'

const auth = useAuthStore()
const config = useConfigStore()

// Titolo e favicon della scheda seguono le opzioni globali, anche dopo una
// modifica dalla pagina Opzioni (che ricarica la config pubblica).
watchEffect(() => {
  document.title = config.siteTitle
  document.querySelector('link[rel="icon"]')?.setAttribute('href', config.siteIcon)
})
</script>
