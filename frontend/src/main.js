import { createApp } from 'vue'
import App from './App.vue'
import { projectName } from './app-config.js'

import './style.css'
import './account-history.css'
import './identity.css'
import './design-system.css'
import './account-menu.css'

document.title = projectName

createApp(App).mount('#app')