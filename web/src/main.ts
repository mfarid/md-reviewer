import { createApp } from 'vue'
import App from './App.vue'
import './style.css'

const root = document.getElementById('app')!
createApp(App, {
  username: root.dataset.user!,
  localMode: root.dataset.localMode === 'true',
}).mount(root)
