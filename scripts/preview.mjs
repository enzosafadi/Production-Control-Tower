import { spawn } from 'node:child_process';
const args=process.argv.slice(2);
const value=(name,fallback)=>{const i=args.indexOf(name);return i<0?fallback:args[i+1];};
const child=spawn('python',['-m','streamlit','run','app.py','--server.address',value('--host','127.0.0.1'),'--server.port',value('--port','4173'),'--server.headless','true','--browser.gatherUsageStats','false'],{stdio:'inherit'});
for(const signal of ['SIGTERM','SIGINT'])process.on(signal,()=>child.kill(signal));
child.on('exit',code=>process.exit(code??1));
