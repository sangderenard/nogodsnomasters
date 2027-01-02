// Trusted local Machine Sim photography. Reuse the Studio's actual property-mesh
// pass for rigid animation, keeping the original vertex buffers resident.
// Load the two large Studio dependency trees sequentially on the local photo host.
const {createStudioPhongGl}=await import('./studio_phong_gl.js');
const {isOpaquePreviewMaterial}=await import('./marble_glass_preview.js');
const {renderStudioPhongFrame}=await import('./studio_phong_frame.js');
const {resolveStudioAgentSettings}=await import('./marble_studio_agent.js');
const get=async path=>{
  const r=await fetch(path);
  if(!r.ok)throw Error(path+' '+r.status);
  return path.endsWith('.bin')?r.arrayBuffer():path.endsWith('.json')?r.json():r.text();
};
const post=value=>fetch('receipt',{method:'POST',body:JSON.stringify(value)});
let base,canvas,gl,kit;
const meshes=new Map();
async function mesh(name,assets){
  if(meshes.has(name))return meshes.get(name);
  const buffer=await get(name+'.bin'),n=buffer.byteLength/76;
  if(!Number.isInteger(n))throw Error('Truncated studio mesh');
  const p=new Float32Array(buffer,0,9*n),v=new Float32Array(buffer,36*n,9*n),m=new Int32Array(buffer,72*n,n);
  const table=assets.materials.pbr,opaque=new Uint8Array(table.records);
  for(let i=0;i<opaque.length;i++){
    const at=i*table.floats_per_record;
    opaque[i]=Number(isOpaquePreviewMaterial(table.data[at+5],table.data[at+7]));
  }
  let k=0;
  for(let id of m){if(id<0||id>=opaque.length)throw Error('Unknown material');k+=opaque[id];}
  const pos=new Float32Array(9*k),norm=new Float32Array(9*k),ids=new Int32Array(3*k),glass=[];
  const point=(a,i)=>[a[i],a[i+1],a[i+2]];
  for(let j=0,a=0;j<n;j++){
    let i=j*9;
    if(opaque[m[j]]){
      for(let t=0;t<9;t++){pos[9*a+t]=p[i+t];norm[9*a+t]=v[i+t];}
      ids[3*a]=ids[3*a+1]=ids[3*a+2]=m[j];a++;
    }else glass.push([point(p,i),point(p,i+3),point(p,i+6),m[j],[point(v,i),point(v,i+3),point(v,i+6)]]);
  }
  const resource={solid:k?kit.packedMesh(pos,norm,ids):null,glass:glass.length?kit.transparentMesh(glass):null};
  meshes.set(name,resource);return resource;
}
for(;;){
  const reply=await fetch('job');
  if(reply.status===204)continue;
  if(!reply.ok)break;
  const {id,request}=await reply.json();
  try{
    if(!base)base=await Promise.all(['assets.json','defaults.json','shaders/base_material.webgl.studio.vert.glsl',
      'shaders/base_material.webgl.shadow.frag.glsl'].map(get));
    const [assets,defaults,vertex,fragment]=base;
    const {width,height,exposure,instances,shot}=request;
    if(!canvas){
      canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;
      gl=canvas.getContext('webgl2',{antialias:true,preserveDrawingBuffer:true});
      if(!gl||!gl.getExtension('EXT_color_buffer_float'))throw Error('Studio requires WebGL2 float colour');
      kit=createStudioPhongGl(gl);
    }
    if(width!==canvas.width||height!==canvas.height)throw Error('The sensor changed during the take');
    const resolved=await resolveStudioAgentSettings(shot,{assets,defaults,aspect:width/height});
    const propertyMeshes=[];
    let triangles=0;
    for(const {name,matrix} of instances){
      const part=await mesh(name,assets);
      triangles+=((part.solid?.count??0)+(part.glass?.count??0))/3;
      propertyMeshes.push({...part,matrix:new Float32Array(matrix)});
    }
    renderStudioPhongFrame({gl,assets,shaders:{vertex,fragment},lighting:resolved.settings.lighting,
      prepared:resolved.prepared,camera:resolved.camera,width,height,propertyMeshes,
      exposureStops:exposure,referenceLights:true,replaceRoom:request.replaceRoom});
    const error=gl.getError();if(error||gl.isContextLost())throw Error('Studio GL status '+error);
    await post({id,ok:true,triangles,png:canvas.toDataURL('image/png').split(',')[1]});
  }catch(error){await post({id,ok:false,error:String(error?.stack||error).slice(0,2048)});}
}
