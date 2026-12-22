// Films a page one frame at a time. usage: node film.mjs page.html out.mp4 from to params.json [t1,t2,... stills instead]
// The page defines start(params), frame(t) and shot(), and draws any moment on its own, so two tabs can share the work.
import http from 'http';import fs from 'fs';import path from 'path';import{spawn}from'child_process';import{createRequire}from'module';import{fileURLToPath}from'url';
const req=createRequire(import.meta.url),pw=req('playwright');
const dir=path.dirname(fileURLToPath(import.meta.url)),[,,page,out,from,to,params,stills]=process.argv,P=JSON.parse(fs.readFileSync(params));
const srv=http.createServer((q,r)=>{const n=decodeURIComponent(path.basename(q.url)),f=[dir,path.join(dir,'..','fonts')].map(d=>path.join(d,n)).find(fs.existsSync);if(!f)return r.writeHead(404).end();r.writeHead(200,{'content-type':f.endsWith('js')?'text/javascript':'text/html'});fs.createReadStream(f).pipe(r)}).listen(0,'127.0.0.1');await new Promise(r=>srv.once('listening',r));
// Drawn on the processor unless asked otherwise, so that every machine gets the same pictures. --gpu sets LAB_GPU.
const b=await pw.chromium.launch(process.env.LAB_GPU?{channel:'chromium',args:['--enable-gpu','--ignore-gpu-blocklist']}:{args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const open=async()=>{const p=await b.newPage();p.on('pageerror',e=>console.error('page:',e.message));p.on('console',m=>m.type()==='error'&&!/404/.test(m.text())&&console.error(m.text()));await p.goto(`http://127.0.0.1:${srv.address().port}/${page}`);await p.waitForFunction('window.start');await p.evaluate(x=>start(x),P);return p};
const shoot=(p,t)=>p.evaluate(t=>{frame(t);return shot().slice(23)},t).then(s=>Buffer.from(s,'base64'));
if(stills){const p=await open();for(const t of stills.split(','))fs.writeFileSync(`${out}_${t}.jpg`,await shoot(p,+t))}
else{const a=Math.round(from*30),n=Math.round(to*30),ps=await Promise.all([open(),open()]),ff=spawn('ffmpeg',['-y','-v','error','-f','image2pipe','-c:v','mjpeg','-framerate','30','-i','-','-c:v','libx264','-crf','17','-preset','veryfast','-pix_fmt','yuv420p','-video_track_timescale','15360',out],{stdio:['pipe','inherit','inherit']});
for(let i=a;i<n;i+=2){const fr=await Promise.all(ps.map((p,k)=>i+k<n?shoot(p,(i+k)/30):null));for(const f of fr)if(f&&!ff.stdin.write(f))await new Promise(r=>ff.stdin.once('drain',r))}
ff.stdin.end();const c=await new Promise(r=>ff.on('close',r));if(c)process.exitCode=1}
await b.close();srv.close();
