import '@gouvfr/dsfr/dist/dsfr.min.css'
import '@gouvfr/dsfr/dist/utility/icons/icons.min.css'
import '@gouvfr/dsfr/dist/utility/utility.min.css'
import VueDsfr from '@gouvminint/vue-dsfr'
import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './app.vue'
import router from './router'
import { initCrisp } from './services/crisp'
import { initMatomo } from './services/matomo'
import { initSentry } from './services/sentry'
import { initChunkErrorReload } from './utils/chunk-reload'
import './styles/premium-design.css'

const pinia = createPinia()
const app = createApp(App)

app.use(router)
app.use(pinia)
app.use(VueDsfr)

initChunkErrorReload(router)
initSentry(app, router)
initMatomo(router)
initCrisp()

app.mount('#app')
