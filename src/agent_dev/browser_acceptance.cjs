// A private browser harness. It serves only the supplied project asset list.
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const {once} = require('node:events');
const request = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const output = process.argv[3];
const checks = [];
const result = {status: 'inconclusive', reason: 'browser_runtime_unavailable', checks};
const csp = "sandbox allow-scripts; default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'";
const types = {'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript',
  '.mjs':'text/javascript','.json':'application/json','.svg':'image/svg+xml','.png':'image/png',
  '.jpg':'image/jpeg','.jpeg':'image/jpeg','.gif':'image/gif','.ico':'image/x-icon',
  '.webp':'image/webp','.woff':'font/woff','.woff2':'font/woff2','.txt':'text/plain'};
const root = fs.realpathSync(request.workspace);
const allowed = new Set(request.files.filter(file => types[path.extname(file).toLowerCase()]));
const server = http.createServer((req, res) => {
  try {
    const url = new URL(req.url, 'http://127.0.0.1');
    if (url.pathname === '/') {
      res.writeHead(200, {'Content-Type':'text/html; charset=utf-8'});
      return res.end('<iframe id="app" sandbox="allow-scripts" src="/workspace/index.html"></iframe>');
    }
    const name = decodeURIComponent(url.pathname).replace(/^\/workspace\//, '');
    if (!url.pathname.startsWith('/workspace/') || !allowed.has(name)) throw Error('Not found');
    const filename = fs.realpathSync(path.join(root, name));
    const relative = path.relative(root, filename);
    if (relative.startsWith('..') || path.isAbsolute(relative)) throw Error('Outside workspace');
    if (fs.statSync(filename).size > 256000) throw Error('Too large');
    res.writeHead(200, {'Content-Type':types[path.extname(name).toLowerCase()],
      'Content-Security-Policy':csp,'X-Content-Type-Options':'nosniff',
      'Access-Control-Allow-Origin':'null','Cross-Origin-Resource-Policy':'cross-origin'});
    res.end(fs.readFileSync(filename));
  } catch {res.writeHead(404);res.end('Not found');}
});
(async()=>{
  let browser;
  try {
    const {chromium}=require('playwright');
    browser=await chromium.launch(process.platform==='win32'?{channel:'msedge',headless:true}:{headless:true});
    server.listen(0,'127.0.0.1');await once(server,'listening');
    const base='http://127.0.0.1:'+server.address().port;
    const context=await browser.newContext({viewport:{width:1100,height:800}});
    const errors=[];
    await context.route('**/*',route=>route.request().url().startsWith(base+'/')?route.continue():route.abort());
    const page=await context.newPage();
    page.on('pageerror',()=>errors.push('JavaScript runtime error'));
    page.on('response',response=>{if(response.status()>=400)errors.push('Resource HTTP '+response.status());});
    page.on('requestfailed',()=>errors.push('Resource/network request failed'));
    await page.goto(base,{waitUntil:'networkidle',timeout:10000});
    const frame=page.frameLocator('#app');
    await frame.locator('body').waitFor({state:'visible',timeout:5000});
    const text=await frame.locator('body').innerText();
    if(!text.trim())throw Error('页面没有可见文字');
    checks.push({name:'页面可加载且有内容',status:'passed',detail:'index.html 已在隔离 iframe 中实际打开'});
    for(let index=0;index<request.steps.length;index++){
      const step=request.steps[index];
      const actionName={text:'检查文字',click:'点击按钮',fill:'填写输入框'};
      const name=`${index+1}. ${actionName[step.action]||step.action}：${step.text}`;
      try{
        if(step.action==='click')await frame.getByRole('button',{name:step.text,exact:true}).click({timeout:3000});
        else if(step.action==='text')await frame.getByText(step.text,{exact:true}).first().waitFor({state:'visible',timeout:3000});
        else if(step.action==='fill')await frame.getByLabel(step.text,{exact:true}).or(frame.getByPlaceholder(step.text,{exact:true})).fill(step.value,{timeout:3000});
        else throw Error('Unsupported step');
        checks.push({name,status:'passed',detail:'真实浏览器操作通过'});
      }catch{checks.push({name,status:'failed',detail:'找不到目标、预期文字未出现或操作未完成'});break;}
    }
    await page.waitForTimeout(250);
    checks.push({name:'无脚本或资源错误',status:errors.length?'failed':'passed',detail:errors.length?errors.slice(0,5).join('; '):'未捕获到运行错误'});
    result.status=checks.every(check=>check.status==='passed')?'passed':'failed';
    result.reason=result.status==='passed'?'browser_checks_passed':'browser_checks_failed';
  }catch(error){
    if(browser){result.status='failed';result.reason='browser_checks_failed';checks.push({name:'浏览器加载',status:'failed',detail:'页面无法完成加载或没有可见内容'});}
  }finally{
    if(browser)await browser.close().catch(()=>{});
    if(server.listening)await new Promise(resolve=>server.close(resolve));
    fs.writeFileSync(output,JSON.stringify(result));
  }
})();
