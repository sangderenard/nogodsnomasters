"""Full-coverage shadow extension for a persistent Studio Phong capture.

The Studio draw path, material lighting, transparent pass, exposure, and
camera stay in use. Its depth-map producer renders six views of every light
once. A tile binds those cached layers before drawing each linear exposure.
"""

BATCH_LIGHTS = 32
SHADOW_NEAR = .02
SHADOW_FAR = 40
SHADOW_SIZE = 128
PRACTICAL_SHADOW_SIZE = 768
SUN_SHADOW_SIZE = 2048


def point_shadow_fragment(fragment):
    """Use Studio depth comparisons over the six faces of an emitter."""
    start = fragment.index("float light_shadow_visibility(")
    end = fragment.index("\n#endif", start)
    return fragment[:start] + f"""
uniform vec3 uShadowPointPositions[{BATCH_LIGHTS}];
uniform bool uExposureSun;
uniform vec3 uExposureSunTowardV;
uniform mat4 uExposureSunMatrix;
const float pointShadowNear = {SHADOW_NEAR};
const float pointShadowFar = {SHADOW_FAR}.0;
const float pointShadowFocal = 0.7002075382;
float light_shadow_visibility(int light_index, vec3 N, vec3 L) {{
    if (!uShadowEnabled || light_index >= uShadowLightCount) return 1.0;
    if (uExposureSun) {{
        vec3 uvz = (uExposureSunMatrix * vec4(vPosObj,1.0)).xyz*.5+.5;
        vec3 dx=dFdx(uvz),dy=dFdy(uvz);
        float area=dx.x*dy.y-dx.y*dy.x;
        vec2 slope=abs(area)>1e-12 ? vec2(dx.z*dy.y-dx.y*dy.z,dx.x*dy.z-dx.z*dy.x)/area : vec2(0.0);
        float visible = 0.0;
        float bias = mix(.00025,.00065,1.0-max(dot(N,L),0.0));
        for (int y=-1;y<=1;++y) for (int x=-1;x<=1;++x) {{
            vec2 uv = (floor(uvz.xy/uShadowTexelSize)+.5+vec2(float(x),float(y)))*uShadowTexelSize;
            float receiver=uvz.z+dot(slope,uv-uvz.xy);
            visible += receiver-bias<=texture(uShadowMaps,vec3(uv,0.0)).r ? 1.0 : 0.0;
        }}
        return visible/9.0;
    }}
    vec3 ray = vPosObj - uShadowPointPositions[light_index];
    vec3 magnitude = abs(ray);
    int face;
    vec3 direction;
    if (magnitude.x >= max(magnitude.y, magnitude.z)) {{
        face = ray.x >= 0.0 ? 0 : 1;
        direction = vec3(sign(ray.x),0.0,0.0);
    }} else if (magnitude.y >= magnitude.z) {{
        face = ray.y >= 0.0 ? 2 : 3;
        direction = vec3(0.0,sign(ray.y),0.0);
    }} else {{
        face = ray.z >= 0.0 ? 4 : 5;
        direction = vec3(0.0,0.0,sign(ray.z));
    }}
    float distance = max(magnitude.x,max(magnitude.y,magnitude.z));
    if (distance <= pointShadowNear || distance >= pointShadowFar) return 1.0;
    vec3 up = face == 2 || face == 3 ? vec3(0.0,0.0,1.0) : vec3(0.0,1.0,0.0);
    vec3 side = cross(up,-direction);
    vec3 vertical = cross(-direction,side);
    vec2 uv = vec2(dot(ray,side),dot(ray,vertical)) * (.5*pointShadowFocal/distance) + .5;
    float visible = 0.0;
    float bias = mix(.0015,.0045,1.0-max(dot(N,L),0.0));
    for (int y=-1; y<=1; ++y) {{
        for (int x=-1; x<=1; ++x) {{
            float depth = texture(uShadowMaps,vec3(uv+vec2(float(x),float(y))*uShadowTexelSize,
                float(6*light_index+face))).r;
            float blocker = pointShadowFar*pointShadowNear /
                (pointShadowFar-depth*(pointShadowFar-pointShadowNear));
            visible += distance-bias <= blocker ? 1.0 : 0.0;
        }}
    }}
    return visible / 9.0;
}}""" + fragment[end:]


def exposure_fragment(fragment):
    """Keep the authored Studio response and add the parallel incident-light mode."""
    fragment = point_shadow_fragment(fragment)
    anchor = "        // Spot cone: a light with a direction"
    if fragment.count(anchor)!=1:
        raise ValueError("The Studio Phong light loop changed")
    return fragment.replace(anchor, """
#ifdef PLUCK_SHADOW_MAP
        if (uExposureSun) {
            L = uExposureSunTowardV;
            Lcol = uLightColor[i] * uLightIntensity[i] * uLightCalibration;
        }
#endif
""" + anchor)


def shadow_depth_resources(source):
    """Let the existing depth program fill several independently bound atlases."""
    old_start = source.index("  const texture=gl.createTexture(),fbo=gl.createFramebuffer();")
    old_end = source.index("  const mvp=", old_start)
    source = (source[:old_start] + """
  const fbo=gl.createFramebuffer();
  const allocate=(layers,resolution=size)=>{
    if(layers>gl.getParameter(gl.MAX_ARRAY_TEXTURE_LAYERS))
      throw Error('Studio exposure exceeds the shadow array layer limit');
    const texture=gl.createTexture();
    gl.activeTexture(gl.TEXTURE9);gl.bindTexture(gl.TEXTURE_2D_ARRAY,texture);
    gl.texStorage3D(gl.TEXTURE_2D_ARRAY,1,gl.DEPTH_COMPONENT24,resolution,resolution,layers);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY,gl.TEXTURE_COMPARE_MODE,gl.NONE);
    gl.bindFramebuffer(gl.FRAMEBUFFER,fbo);gl.framebufferTextureLayer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,texture,0,0);
    gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)
      throw Error('Studio shadow framebuffer is incomplete');
    gl.bindFramebuffer(gl.FRAMEBUFFER,priorFbo);gl.activeTexture(priorTexture);
    return texture;
  };
  const texture=allocate(layers);
""" + source[old_end:]).replace(
        "return {size,layers,texture,\n    render(lights,casters,far){",
        "return {size,layers,texture,allocate,\n    render(lights,casters,far,target=texture,firstLayer=0,resolution=size){",
    ).replace(
        "gl.DEPTH_ATTACHMENT,texture,0,i);", "gl.DEPTH_ATTACHMENT,target,0,firstLayer+i);",
    ).replace(
        "gl.viewport(0,0,size,size);", "gl.viewport(0,0,resolution,resolution);",
    ).replace(
        "light=>studioShadowMatrix(light.pos,light.dir,far)", "light=>light.matrix??studioShadowMatrix(light.pos,light.dir,far)",
    )
    source = source.replace(
        "gl.uniformMatrix4fv(mvp,false,model?multiply(matrices[i],model):matrices[i]);\n"
        "            gl.bindVertexArray(resource.vao);gl.drawArrays(gl.TRIANGLES,0,resource.count);",
        """const matrix=model?multiply(matrices[i],model):matrices[i];
            gl.uniformMatrix4fv(mvp,false,matrix);
            gl.bindVertexArray(resource.vao);
            if(!resource.shadowRanges)gl.drawArrays(gl.TRIANGLES,0,resource.count);
            else for(const {first,count,lo,hi} of resource.shadowRanges){
              if(intersectsShadowFrustum(matrix,lo,hi))gl.drawArrays(gl.TRIANGLES,first,count);
            }""",
    )
    return """
export function studioSunShadowMatrix(direction,lo,hi){
  const z=unit(direction.map(value=>-value)),up=Math.abs(z[1])>.98?[0,0,1]:[0,1,0];
  const x=unit(cross(up,z)),y=cross(z,x),axes=[x,y,z];
  const limits=axes.map(axis=>{
    const min=axis.reduce((v,a,i)=>v+a*(a<0?hi[i]:lo[i]),0)-.08;
    const max=axis.reduce((v,a,i)=>v+a*(a<0?lo[i]:hi[i]),0)+.08;
    return [min,max];
  });
  const rows=axes.map((axis,i)=>{
    const [min,max]=limits[i],sign=i===2?-1:1;
    return [...axis.map(a=>sign*2*a/(max-min)),-sign*(max+min)/(max-min)];
  });
  return new Float32Array([rows[0][0],rows[1][0],rows[2][0],0,
    rows[0][1],rows[1][1],rows[2][1],0,rows[0][2],rows[1][2],rows[2][2],0,
    rows[0][3],rows[1][3],rows[2][3],1]);
}

function intersectsShadowFrustum(matrix,lo,hi){
  for(let axis=0;axis<3;axis++)for(const sign of [-1,1]){
    const a=matrix[3]+sign*matrix[axis],b=matrix[7]+sign*matrix[4+axis],
      c=matrix[11]+sign*matrix[8+axis],d=matrix[15]+sign*matrix[12+axis];
    if(a*(a>=0?hi[0]:lo[0])+b*(b>=0?hi[1]:lo[1])+c*(c>=0?hi[2]:lo[2])+d<0)
      return false;
  }
  return true;
}
""" + source


def exposure_draw_source(source):
    """Bind independent point-shadow positions using Studio's light ordering."""
    start = source.index("      shadowMatrices=studioShadow.render(")
    end = source.index("      shadowPrepared=true;", start)
    source = source[:start] + """      if(!studioShadow.pointCapture)
        shadowMatrices=studioShadow.render(registeredFixtures.slice(0,2),casters,far);
""" + source[end:]
    before = '    integer(P,"uShadowEnabled",Number(shadowMatrices.length>0)); integer(P,"uShadowLightCount",shadowMatrices.length);'
    after = """    const shadowCount=studioShadow.pointCapture ? registeredFixtures.length : shadowMatrices.length;
    integer(P,"uShadowEnabled",Number(shadowCount>0)); integer(P,"uShadowLightCount",shadowCount);
    if(studioShadow.pointCapture&&shadowCount){
      const previous=gl.getParameter(gl.ACTIVE_TEXTURE);
      gl.activeTexture(gl.TEXTURE9);gl.bindTexture(gl.TEXTURE_2D_ARRAY,studioShadow.texture);
      gl.activeTexture(previous);
      gl.uniform3fv(loc(P,"uShadowPointPositions[0]"),new Float32Array(registeredFixtures.flatMap(light=>light.pos)));
    }
    const sun=studioShadow.sun;
    const sunEnabled=loc(P,"uExposureSun");
    if(sunEnabled!==null)gl.uniform1i(sunEnabled,Number(Boolean(sun)));
    if(sun){
      const m=faced(view),[x,y,z]=sun.toward;
      gl.uniform3fv(loc(P,"uExposureSunTowardV"),
        [m[0]*x+m[4]*y+m[8]*z,m[1]*x+m[5]*y+m[9]*z,m[2]*x+m[6]*y+m[10]*z]);
      gl.uniformMatrix4fv(loc(P,"uExposureSunMatrix"),false,sun.matrix);
    }"""
    if source.count(before) != 1:
        raise ValueError("The Studio draw module's shadow uniforms changed")
    return source.replace(before, after)


def point_shadow_frame(source):
    """Prepare all point shadows before the first tile in the same WebGL context."""
    source = source.replace(
        "const maxLights=referenceLights?160:STUDIO_PHONG_MAX_LIGHTS;", f"const maxLights={BATCH_LIGHTS};",
    ).replace(
        "const studioShadow=createStudioShadowPass(gl);",
        f"const studioShadow=createStudioShadowPass(gl,{{layers:{6*BATCH_LIGHTS},size:{SHADOW_SIZE}}});",
    ).replace(
        "export function prepareStudioPhongExposure", "export async function prepareStudioPhongExposure",
    ).replace(
        'import {createStudioShadowPass}', 'import {createStudioShadowPass,studioSunShadowMatrix}',
    )
    source=source.replace(
        "  const importedSet=split(importedScene?scene.importedSceneFaces():[]);",
        """  const sectionZ=importedScene&&Number.isFinite(assets.houseSectionZ)?
    importedScene.place([0,0,assets.houseSectionZ])[2]:Infinity;
  const sectionFaces=importedScene?architectureSectionFaces(scene.importedSceneFaces(),sectionZ):[];
  const importedSet=split(sectionFaces);""")
    start = source.index("  const meshLights=studioPhongEmissiveMeshLights(")
    end = source.index("  const studioDof=createStudioDof(", start)
    source = source[:start] + """
  const visiblePracticals=new Set((assets.visualEmissionOnly??[]).map(name=>ids[name]));
  const meshLights=studioPhongEmissiveMeshLights(
    sectionFaces.filter(face=>!visiblePracticals.has(face[3])),pbr);
  const authored=(assets.cutawaySources??[]).map(record=>({...record,pos:importedScene.place(record.pos)}))
    .filter(light=>light.pos[2]<=sectionZ);
  const sun=assets.cutawaySun;
  const sunLight=sun?{pos:[0,0,0],area:1,strength:1,color:sun.color_linear,mat:-1,shape:"bare"}:null;
  const registeredFixtures=[...authored,...meshLights,...(sun?[sunLight]:[])];
  const batches=[];
  for(let start=0;start<authored.length;start+=maxLights)
    batches.push(authored.slice(start,start+maxLights));
  const practicalBatches=batches.length;
  for(let start=0;start<meshLights.length;start+=maxLights)
    batches.push(meshLights.slice(start,start+maxLights));
  if(sun)batches.push([sunLight]);
  const noShadows={...studioShadow,pointCapture:true};
  const directions=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]];
""" + source[end:]
    anchor = "  return function drawExposureTile("
    at = source.index(anchor)
    source = source[:at] + f"""
  const shadowStart=performance.now();
  const sections=new Set((assets.sectionShadowMaterials??[]).map(name=>ids[name]));
  const partitionCasters=sections.size ? G.mesh(importedSet.transparent.filter(face=>sections.has(face[3]))) : null;
  const casters=[{{resource:resources.importedSceneMesh}},{{resource:partitionCasters}}];
  const positionUniform=gl.getUniformLocation(P,"uShadowPointPositions[0]");
  if(positionUniform===null)throw Error('Studio point shadow uniforms are unavailable');
  const shadows=[];
  for(const [index,lights] of batches.entries()){{
    const solar=sun&&lights[0]===sunLight;
    const size=solar?{SUN_SHADOW_SIZE}:index<practicalBatches?{PRACTICAL_SHADOW_SIZE}:{SHADOW_SIZE};
    let sunShadow=null;
    if(solar){{
      const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];
      for(const caster of casters)for(const range of caster.resource?.shadowRanges??[])
        for(let i=0;i<3;i++){{lo[i]=Math.min(lo[i],range.lo[i]);hi[i]=Math.max(hi[i],range.hi[i]);}}
      const length=Math.hypot(...sun.direction);
      sunShadow={{toward:sun.direction.map(v=>-v/length),matrix:studioSunShadowMatrix(sun.direction,lo,hi)}};
    }}
    const faces=solar?[{{matrix:sunShadow.matrix}}]:lights.flatMap(light=>directions.map(dir=>({{pos:light.pos,dir}})));
    const texture=studioShadow.allocate(faces.length,size);
    for(let start=0;start<faces.length;start+=12){{
      studioShadow.render(faces.slice(start,start+12),casters,{SHADOW_FAR},texture,start,size);
      const fence=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0);
      gl.flush();
      let status;
      while((status=gl.clientWaitSync(fence,0,0))===gl.TIMEOUT_EXPIRED)
        await new Promise(resolve=>setTimeout(resolve,1));
      gl.deleteSync(fence);
      if(status===gl.WAIT_FAILED||gl.isContextLost())
        throw Error('Studio shadow map GPU work did not finish');
    }}
    shadows.push({{...studioShadow,size,texture,pointCapture:true,sun:sunShadow}});
  }}
  const shadowMs=performance.now()-shadowStart;
  if(gl.getError()!==gl.NO_ERROR)throw Error('Studio point shadow atlas could not be rendered');
""" + source[at:]
    source = source.replace(
        "importedSceneMesh:importedScene?G.mesh(importedSet.opaque):null",
        "importedSceneMesh:importedScene?spatialShadowMesh(G,importedSet.opaque):null",
    )
    source = source.replace(
        "lighting,prepared,camera,importedScene=null", "lighting,prepared,camera:baseCamera,importedScene=null",
    ).replace(
        "nearFloor=0,excludeGlass=0}){",
        "nearFloor=0,excludeGlass=0,assetCamera=null}){\n  let camera=baseCamera;",
    ).replace(
        "  const eye=studio(camera.eye_m),target=studio(camera.target_m);",
        """  let eye=studio(camera.eye_m),target=studio(camera.target_m);
  if(assetCamera){
    eye=importedScene.place(assetCamera.eye_m);target=importedScene.place(assetCamera.target_m);
    const distance=Math.hypot(...target.map((v,i)=>v-eye[i]))*subject.unitM;
    const focus=Math.max(.075,assetCamera.floor?3*distance:distance),f=.025;
    camera={...camera,fov_degrees:assetCamera.fov_degrees,tilt_shift:[0,0],
      focal_length_m:f,aperture_radius_m:f/32,focus_distance_m:focus,image_distance_m:f*focus/(focus-f)};
  }""",
    ).replace(
        "  if(nearFloor){",
        """  if(assetCamera){
    const {min,max}=importedScene.geometryBounds,depths=[];
    for(const x of [min[0],max[0]])for(const y of [min[1],max[1]])for(const z of [min[2],max[2]]){
      const p=importedScene.place([x,y,z]);
      depths.push(-(view[2]*p[0]+view[6]*p[1]+view[10]*p[2]+view[14]));
    }
    const nearest=Math.min(...depths),farthest=Math.max(...depths);
    clip.near=nearest>0?nearest*.84:importedScene.scale*.06;
    clip.far=Math.max(clip.near+.1,farthest*1.04);
  }
  if(nearFloor){""",
    )
    source += """
export function architectureSectionFaces(faces,plane){
  if(!Number.isFinite(plane))return faces;
  const section=[];
  const interpolate=(a,b,t)=>a.map((v,i)=>v+t*(b[i]-v));
  for(const face of faces){
    const inside=[0,1,2].map(i=>face[i][2]<=plane);
    if(inside.every(Boolean)){section.push(face);continue;}
    if(!inside.some(Boolean))continue;
    const polygon=[];
    for(let i=0;i<3;i++){
      const j=(i+1)%3,a=face[i],b=face[j];
      if(inside[i])polygon.push([a,face[4][i]]);
      if(inside[i]!==inside[j]&&a[2]!==plane&&b[2]!==plane){
        const t=(plane-a[2])/(b[2]-a[2]);
        const point=interpolate(a,b,t);point[2]=plane;
        polygon.push([point,interpolate(face[4][i],face[4][j],t)]);
      }
    }
    for(let i=1;i+1<polygon.length;i++){
      const triangle=[polygon[0],polygon[i],polygon[i+1]];
      const clipped=[...triangle.map(pair=>pair[0]),face[3],triangle.map(pair=>pair[1]),...face.slice(5)];
      clipped.lightGroup=face.lightGroup;clipped.probeGlazing=face.probeGlazing;
      section.push(clipped);
    }
  }
  return section;
}

function spatialShadowMesh(G,faces){
  const cells=new Map(),step=.75;
  for(const face of faces){
    const [a,b,c]=face;
    const key=a.map((v,i)=>Math.floor((v+b[i]+c[i])/(3*step))).join(',');
    if(!cells.has(key))cells.set(key,{faces:[],lo:[Infinity,Infinity,Infinity],hi:[-Infinity,-Infinity,-Infinity]});
    const cell=cells.get(key);
    cell.faces.push(face);
    for(let i=0;i<3;i++){
      cell.lo[i]=Math.min(cell.lo[i],a[i],b[i],c[i]);cell.hi[i]=Math.max(cell.hi[i],a[i],b[i],c[i]);
    }
  }
  const ordered=new Array(faces.length),ranges=[];
  let at=0;
  for(const cell of cells.values()){
    ranges.push({first:3*at,count:3*cell.faces.length,lo:cell.lo,hi:cell.hi});
    for(const face of cell.faces)ordered[at++]=face;
  }
  const mesh=G.mesh(ordered);
  mesh.shadowRanges=ranges;
  return mesh;
}
"""
    source = source.replace("if(error)throw new Error", "if(error||gl.isContextLost())throw new Error")
    return source.replace("index===0?shadowForExposure:noShadows", "shadows[index]").replace(
        "lens,peak,meshLights:", "lens,peak,shadowMs,shadowedLights:registeredFixtures.length,"
        "shadowMapFaces:(registeredFixtures.length-Number(!!sun))*6+Number(!!sun),"
        "directionalSun:sun?.direction??null,defaultStudioLights:0,meshLights:",
    )
