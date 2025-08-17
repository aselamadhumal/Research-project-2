const { contextBridge } = require('electron')
contextBridge.exposeInMainWorld('env', {
  BACKEND_WS: process.env.BACKEND_WS || 'http://localhost:5000'
})
