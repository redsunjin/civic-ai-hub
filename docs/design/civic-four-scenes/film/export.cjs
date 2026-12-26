const {chromium}=require(process.env.PLAYWRIGHT_PATH || 'playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
(async()=>{
 const browser=await chromium.launch({args:['--single-process'],executablePath:process.env.CHROME_PATH});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:810}});
  const fs=require('node:fs');
  const read=file=>fs.readFileSync(path.join(__dirname,file));
  const source=read('film.html').toString().replace("location.search!=='?render'","false")
    .replace('../art/story.png','data:image/png;base64,'+read('../art/story.png').toString('base64'))
    .replace('../ci/wordmark-light.svg','data:image/svg+xml;base64,'+read('../ci/wordmark-light.svg').toString('base64'));
  await page.setContent(source);
  await page.waitForFunction(()=>typeof window.draw==='function');
  const ff=spawn('ffmpeg',['-loglevel','error','-y','-f','image2pipe','-framerate','24','-i','-','-an','-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',process.argv[2]||'civic-ai.mp4'],{stdio:['pipe','inherit','inherit']});
  const done=once(ff,'close');
  for(let frame=0;frame<720;frame++){
   const data=await page.evaluate(t=>{window.draw(t);return document.querySelector('canvas').toDataURL('image/jpeg',.96).split(',')[1]},frame/24);
   if(!ff.stdin.write(Buffer.from(data,'base64')))await once(ff.stdin,'drain')
  }
  ff.stdin.end();
  if((await done)[0])throw Error('Encoding failed')
 }finally{await browser.close()}
})();
