(()=>{const TD=new TextDecoder(),dc=async b=>{b=new Uint8Array(b);if(String.fromCharCode(b[0],b[1],b[2],b[3])!="SBM\x02")throw Error('SBM');
 const n=b[4]|b[5]<<8|b[6]<<16|b[7]<<24,m=JSON.parse(TD.decode(b.slice(8,8+n))),c=b.slice(8+n);if((m.compression||'zlib')=='lzma')throw Error('SBM lzma');
 const p=new Uint8Array(await new Response(new Blob([c]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());return U(m,p)};
function U(m,p){const w=m.width|0,h=m.height|0,F=m.frames?.length?m.frames:['default'],L=m.layers?.length?m.layers:['base'],S=w*h*4,im={};let o=0;
 for(const f of F){im[f]={};for(const l of L){const a=new Uint8ClampedArray(S);a.set(p.slice(o,o+S));im[f][l]=a;o+=S}}
 const C={};for(const f of F){const d=new Uint8ClampedArray(S);for(const l of L){const s=im[f][l];if(!s)continue;for(let i=0;i<S;i+=4){const sa=s[i+3]/255,da=d[i+3]/255,oa=sa+da*(1-sa);if(!oa)continue;const k=sa/oa, j=da*(1-sa)/oa;d[i]=s[i]*k+d[i]*j;d[i+1]=s[i+1]*k+d[i+1]*j;d[i+2]=s[i+2]*k+d[i+2]*j;d[i+3]=oa*255}}C[f]=d}
 return{w,h,fps:+m.fps||0,meta:m.meta||{},layers:L,frames:F,animations:m.animations||{},comp:C}}
function R(cv,d,o={}){const s=Math.max(1,+((o.scale??cv.dataset.scale)??1)),w=d.w,h=d.h;cv.width=w;cv.height=h;cv.style.width=w*s+'px';cv.style.height=h*s+'px';cv.style.imageRendering='pixelated';
 const x=cv.getContext('2d');x.imageSmoothingEnabled=!1;let seq=d.frames,an=o.anim??cv.dataset.anim??'',fps=+o.fps||+d.fps||4;
 if(an&&d.animations[an]){const A=d.animations[an];if(A.frames?.length)seq=A.frames;if(+A.fps)fps=+A.fps}
 let i=0,t=0,dr=()=>{const f=seq[i%seq.length]||d.frames[0];x.putImageData(new ImageData(d.comp[f]||new Uint8ClampedArray(w*h*4),w,h),0,0)};
 dr();if(seq.length>1)t=setInterval(()=>{i++;dr()},1000/(fps>0?fps:4));return{stop(){t&&clearInterval(t)}}}
const g=async u=>dc(await (await fetch(u)).arrayBuffer());
async function upImg(img){if(img.dataset.sbmDone)return;const src=img.getAttribute('src')||'';if(!/\.sbm(\?|#|$)/i.test(src))return;img.dataset.sbmDone=1;
 try{const d=await g(src),cv=document.createElement('canvas');cv.className=img.className;if(img.id)cv.id=img.id;cv.dataset.sbm='1';
 R(cv,d,{scale:img.getAttribute('scale')||img.dataset.scale||1,anim:img.getAttribute('anim')||img.dataset.anim||''});img.replaceWith(cv)}catch(e){console.error(e)}}
function scan(r=document){r.querySelectorAll?.('img[src]:not([data-sbm-done])').forEach(upImg)}
if(typeof HTMLElement!='undefined'&&typeof customElements!='undefined'){class E extends HTMLElement{static observedAttributes=['src','scale','anim'];connectedCallback(){this.go()}attributeChangedCallback(n,_,v){if(n=='src'){this._s='';this.go()}else if(this._d){this._t?.stop?.();this._t=R(this._c,this._d,{scale:this.getAttribute('scale')||1,anim:this.getAttribute('anim')||''})}}
 async go(){const src=this.getAttribute('src');if(!src||src==this._s)return;this._s=src;try{const d=await g(src);this._d=d;let c=this.querySelector('canvas');if(!c){c=document.createElement('canvas');this.innerHTML='';this.appendChild(c)}this._c=c;this._t?.stop?.();this._t=R(c,d,{scale:this.getAttribute('scale')||1,anim:this.getAttribute('anim')||''})}catch(e){console.error(e)}}}
customElements.get('sunlit-bitmap')||customElements.define('sunlit-bitmap',E);}
const mo=new MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes){if(n.nodeType!=1)continue;n.tagName=='IMG'?upImg(n):scan(n)}});
const st=()=>{scan(document);mo.observe(document.documentElement,{childList:!0,subtree:!0})};document.readyState=='loading'?document.addEventListener('DOMContentLoaded',st):st();
window.SunlitBitmap={render:R,parse:dc,upgrade:scan};})();
