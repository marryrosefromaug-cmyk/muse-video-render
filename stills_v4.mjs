// Local stills: render cue frames from a scene, save jpgs + print __cues
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import puppeteer from 'puppeteer-core';
const sceneDir = path.resolve(process.argv[2]);
const outDir = path.resolve(process.argv[3]);
const times = process.argv[4].split(',').map(Number);
fs.mkdirSync(outDir, {recursive:true});
const MIME={'.html':'text/html','.js':'text/javascript','.json':'application/json','.woff2':'font/woff2'};
const server=http.createServer((req,res)=>{const u=decodeURIComponent(new URL(req.url,'http://x').pathname);
  const f=u.startsWith('/project/')?path.join(sceneDir,u.slice(9)):null;
  if(!f||!fs.existsSync(f)||fs.statSync(f).isDirectory()){res.writeHead(404);return res.end();}
  res.writeHead(200,{'Content-Type':MIME[path.extname(f)]||'application/octet-stream'});fs.createReadStream(f).pipe(res);});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const port=server.address().port;
const exe=process.env.R3D_BROWSER;
const browser=await puppeteer.launch({executablePath:exe,headless:'new',protocolTimeout:300000,
  args:['--no-sandbox','--disable-dev-shm-usage','--enable-unsafe-swiftshader','--window-size=1200,1000']});
const page=await browser.newPage();
const CDN=[[/^https:\/\/cdn\.jsdelivr\.net\/npm\/three@[^/]+\//,'node_modules/three/'],
 [/^https:\/\/cdn\.jsdelivr\.net\/npm\/@fontsource\/montserrat@[^/]+\//,'node_modules/@fontsource/montserrat/'],
 [/^https:\/\/cdn\.jsdelivr\.net\/npm\/@fontsource\/anton@[^/]+\//,'node_modules/@fontsource/anton/']];
await page.setRequestInterception(true);
page.on('request',req=>{const u=req.url().split('?')[0];
  for(const[re,local]of CDN)if(re.test(u)){const f=path.join(process.cwd(),local,u.replace(re,''));
    if(fs.existsSync(f))return req.respond({status:200,contentType:MIME[path.extname(f)]||'application/octet-stream',headers:{'Access-Control-Allow-Origin':'*'},body:fs.readFileSync(f)});}
  req.continue();});
page.on('pageerror',e=>console.error('[page error]',e.message));
await page.goto(`http://127.0.0.1:${port}/project/shot.html?scale=0.5&render=1&rs=0.75`,{waitUntil:'load',timeout:120000});
await page.waitForFunction(()=>window.__ready,{timeout:120000});
const cues=await page.evaluate(()=>window.__cues);
console.log(JSON.stringify(cues,null,0));
for(const t of times){
  const data=await page.evaluate((tt)=>window.__frame(Math.round(tt*30)),t);
  fs.writeFileSync(path.join(outDir,`still_${t.toFixed(2)}.jpg`),Buffer.from(data.split(',')[1],'base64'));
  console.log('still',t);
}
await browser.close(); server.close();
