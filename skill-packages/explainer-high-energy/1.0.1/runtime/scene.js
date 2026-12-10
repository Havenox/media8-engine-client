export function seek(node,t){node.style.transform='translateY('+Math.round(32*(1-Math.min(1,t*2)))+'px)';node.style.opacity=String(Math.min(1,t*2));}
