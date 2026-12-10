// Media8. O tempo em segundos vem da timeline do HyperFrames.
export function liquidGlass(root, options = {}) {
  const ns = "http://www.w3.org/2000/svg";
  const id = "lg-refract-" + root.id;
  if (!root.id || document.getElementById(id)) throw Error("Identificador de instância obrigatório");
  const w = root.clientWidth, h = root.clientHeight;
  const radius = Math.min(32, w/2, h/2), edge = Math.max(3, radius*0.7);
  const canvas = document.createElement("canvas");
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d"), pixels = ctx.createImageData(w,h);
  const sdf = (x,y) => {
    const qx=Math.abs(x-w/2)-w/2+radius, qy=Math.abs(y-h/2)-h/2+radius;
    return Math.hypot(Math.max(0,qx),Math.max(0,qy))+Math.min(Math.max(qx,qy),0)-radius;
  };
  for(let y=0;y<h;y++) for(let x=0;x<w;x++) {
    const d=sdf(x,y), t=Math.max(0,1-Math.abs(d)/edge);
    const dx=(sdf(x+1,y)-sdf(x-1,y))/2, dy=(sdf(x,y+1)-sdf(x,y-1))/2;
    const p=4*(y*w+x);
    pixels.data.set([128+124*dx*t*t,128+124*dy*t*t,128,255],p);
  }
  ctx.putImageData(pixels,0,0);
  const svg=document.createElementNS(ns,"svg");
  svg.setAttribute("width",0); svg.setAttribute("height",0);
  const filter=document.createElementNS(ns,"filter");
  filter.id=id; filter.setAttribute("color-interpolation-filters","sRGB");
  const map=document.createElementNS(ns,"feImage");
  map.setAttribute("href",canvas.toDataURL()); map.setAttribute("result","sdf-map");
  map.setAttribute("preserveAspectRatio","none");
  const displacement=document.createElementNS(ns,"feDisplacementMap");
  for (const [key,val] of Object.entries({in:"SourceGraphic",in2:"sdf-map",scale:options.refract===false?0:24,xChannelSelector:"R",yChannelSelector:"G","color-interpolation-filters":"sRGB"}))
    displacement.setAttribute(key,val);
  filter.append(map,displacement); svg.append(filter); root.before(svg);
  root.dataset.m8Glass="true";
  root.style.borderRadius=radius+"px"; root.style.backdropFilter="url(#"+id+")";
  root.style.border="1px solid rgba(255,255,255,.62)";
  root.style.boxShadow="inset 1px 1px 1px rgba(255,255,255,.9),0 9px 24px rgba(0,0,0,.18)";
  function seek(seconds,luminance=0.4) {
    const light=luminance>0.46;
    root.style.color=light?"#121218":"#fff";
    root.style.backgroundColor=light?"rgba(255,255,255,.48)":"rgba(0,0,0,.48)";
    root.style.backgroundImage="linear-gradient("+(112+12*Math.sin(seconds))+"deg,rgba(255,255,255,.24),transparent 32%,transparent 84%,rgba(255,255,255,.12))";
  }
  seek(0,options.luminance);
  return {seek,dispose(){svg.remove();root.style.backdropFilter="none";delete root.dataset.m8Glass;}};
}
