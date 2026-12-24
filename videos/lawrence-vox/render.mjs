import {bundle} from '@remotion/bundler';import {selectComposition,renderMedia} from '@remotion/renderer';import path from 'path';
const browserExecutable=process.env.CHROME_PATH;const serveUrl=await bundle({entryPoint:path.resolve('src/index.ts')});
const composition=await selectComposition({serveUrl,id:'Lawrence',browserExecutable});let l=0;
await renderMedia({serveUrl,composition,codec:'h264',crf:19,colorSpace:'bt709',pixelFormat:'yuv420p',imageFormat:'jpeg',jpegQuality:95,audioBitrate:'256k',concurrency:4,outputLocation:'out.mp4',browserExecutable,onProgress:({progress})=>{if(progress-l>.1){l=progress;console.log(progress.toFixed(2))}}});
