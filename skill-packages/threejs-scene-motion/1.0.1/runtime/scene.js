import * as THREE from "./three.module.js";
export function createScene(canvas) {
  const renderer=new THREE.WebGLRenderer({canvas, antialias:true, preserveDrawingBuffer:true});
  const width=canvas.clientWidth||canvas.width, height=canvas.clientHeight||canvas.height;
  renderer.setSize(width,height,false);
  const scene=new THREE.Scene(); scene.background=new THREE.Color(0x141326);
  const camera=new THREE.PerspectiveCamera(42,width/height,0.01,100); camera.position.z=4;
  const geometry=new THREE.TorusKnotGeometry(.86,.24,144,24);
  const material=new THREE.MeshStandardMaterial({color:0xfdbb60,metalness:.64,roughness:.28});
  const mesh=new THREE.Mesh(geometry,material); scene.add(mesh);
  scene.add(new THREE.HemisphereLight(0xe4f5ff,0x654173,1.7));
  const key=new THREE.DirectionalLight(0xffebca,3);key.position.set(2,3,4);scene.add(key);
  const seek=t=>{mesh.rotation.set(.24+t*.23,t*.65,0);renderer.render(scene,camera);};
  seek(0);return {seek,dispose(){geometry.dispose();material.dispose();renderer.dispose();}};
}
