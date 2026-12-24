// Fork-only launcher for `npm run dev:shell` (see INTEGRATION.md).
// Starts the asset-free Vite web shell on 0.0.0.0:5848 and opts in to
// HUMANOIT_DEV_ALLOWED_HOSTS=true so proxied preview hosts load. This mode
// serves no private character pack: the petite/backend modes keep Vite's
// default localhost host check. Cross-platform (no shell env syntax).
import {spawn} from 'node:child_process'
import {fileURLToPath} from 'node:url'

const viteBin=fileURLToPath(new URL('../node_modules/vite/bin/vite.js',import.meta.url))
const args=['--mode','web','--host','0.0.0.0','--port','5848',...process.argv.slice(2)]
const child=spawn(process.execPath,[viteBin,...args],{
  stdio:'inherit',
  env:{...process.env,HUMANOIT_DEV_ALLOWED_HOSTS:process.env.HUMANOIT_DEV_ALLOWED_HOSTS??'true'}
})
child.on('error',error=>{console.error(error.message);process.exitCode=1})
child.on('exit',(code,signal)=>{
  if(signal)process.kill(process.pid,signal)
  else process.exitCode=code??1
})
for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>child.kill(signal))
