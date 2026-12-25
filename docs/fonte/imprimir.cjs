// Somente HTML local. Não há servidor, captura de desktop ou acesso a perfis do navegador.
const fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
const [file,tmp,step]=process.argv.slice(2);
(async()=>{
 const options={headless:true,args:['--disable-background-networking','--disable-sync','--no-first-run']};
 const exe=process.env.LUMEN_EDGE||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
 if(fs.existsSync(exe)) options.executablePath=exe;
 const browser=await chromium.launch(options);
 try{
  const c=await browser.newContext({offline:true,serviceWorkers:'block',viewport:{width:1480,height:1010}});
  const tab=await c.newPage();
  const errors=[];
  tab.on('pageerror',e=>errors.push(String(e)));
  await tab.goto(pathToFileURL(file).href);
  await tab.evaluate(()=>document.fonts.ready);
  await tab.emulateMedia({media:'print'});
  const data=await tab.evaluate(step=>{
    document.documentElement.classList.add('pdf');
    const pages=[...document.querySelectorAll('.sheet')];
    const missing=[...document.querySelectorAll('a[href^="#"]')].filter(a=>!document.getElementById(a.hash.slice(1)));
    if(missing.length)throw Error('Âncora interna inválida');
    return pages.map(p=>{
      let available=()=>p.getBoundingClientRect().bottom-82-p.querySelector('.content').getBoundingClientRect().bottom;
      if(step==='medir'&&p.id!=='capa'){
        for(let tenth=172;tenth>=134;tenth--){
          p.style.setProperty('--print-size',tenth/10+'px');
          if(available()>6)break;
        }
      }
      return {id:p.id,unused:Math.floor(available()),font:parseFloat(getComputedStyle(p).fontSize),
              horizontal:p.scrollWidth-p.clientWidth};
    });
  },step);
  fs.writeFileSync(path.join(tmp,'layout.json'),JSON.stringify(data,null,2));
  if(step==='imprimir'){
    await tab.pdf({path:path.join(tmp,'base.pdf'),format:'A4',printBackground:true,preferCSSPageSize:true,tagged:true});
    await tab.emulateMedia({media:'screen'});
    await tab.evaluate(()=>document.documentElement.classList.remove('pdf'));
    for (const w of [1440,970,768,390,320]){
      await tab.setViewportSize({width:w,height:960});
      const report=await tab.evaluate(()=>({
        overflow:document.documentElement.scrollWidth-innerWidth,
        clipped:[...document.querySelectorAll('.sheet')].filter(p=>p.scrollWidth>p.clientWidth+1).map(p=>p.id)
      }));
      if(report.clipped.length||report.overflow>1)errors.push(JSON.stringify({w,...report}));
      if(w===1440||w===390){
        await tab.goto(pathToFileURL(file).href+'#artemis');
        await tab.waitForTimeout(70);
        await tab.screenshot({path:path.join(tmp,'web-'+w+'.png')});
      }
    }
    await tab.setViewportSize({width:1320,height:920});
    const box=tab.locator('#search');
    await tab.keyboard.press('Control+k');
    if(!await box.evaluate(el=>document.activeElement===el))errors.push('Ctrl+K');
    await box.fill('termica ventoinhafora');
    if(!await tab.locator('#vazio').isVisible())errors.push('Busca vazia');
    await box.fill('termica curva');
    if(!await tab.locator('#curva').isVisible()||await tab.locator('#capa').isVisible())errors.push('Busca de curva');
    await box.press('Escape');
    if(!await tab.locator('#capa').isVisible())errors.push('Esc');
    await box.fill('fn2');
    await box.press('Enter');
    if(!tab.url().endsWith('#macros'))errors.push('Busca Fn2');
    await tab.setViewportSize({width:390,height:860});
    await tab.locator('#reveal').click();
    await tab.locator('#topics a[href="#copias"]').click();
    await tab.locator('#copias input').first().check();
    if(!tab.url().endsWith('#copias')||!await tab.locator('#copias input').first().isChecked())errors.push('Checklist');
    console.log('HTML offline conferido em 5 larguras, busca, links, atalhos e lista interativa.');
  }
  if(errors.length)throw Error(errors.join(' / '));
 } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
