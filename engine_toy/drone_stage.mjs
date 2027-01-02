// Read the exact submitted Studio product shot with Studio's own scene builders.
// This only exports instrument inputs. No photograph is taken by this step.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const [turing,directory,defaultsFile,finderDir,chrome,studioAssets] = process.argv.slice(2);
if (finderDir && !chrome) throw new Error("Finder setup requires a Chrome executable");
const web = name => import(pathToFileURL(path.join(turing,"examples/meowdoku/web",name+".js")));
const {resolveStudioAgentSettings} = await web("marble_studio_agent");
const {buildStudioScene,studioSceneMaterials} = await web("studio_scene_builder");
const {applyLightingRackOverrides} = await web("marble_lighting_rack_override");
const {opticsCatalogue} = await web("marble_optics_station");
const {studioScaleTransform} = await web("marble_studio_scale");
const {machinePageCamera} = await web("studio_machine_page");
const {OBJECT_CENTER} = await web("marble_photo");
const {importedSceneSupportY} = await web("marble_imported_scene");
const file = name=>path.join(directory,name);
const load = p=>JSON.parse(fs.readFileSync(p,"utf8"));
const assetFile=studioAssets??path.join(turing,"build/meowdoku/web/assets.json");
const assets=load(assetFile),defaults=load(defaultsFile);
const {phong,...request}=load(file("product-request.json"));
const aspect=phong.width/phong.height;
const {settings,prepared,importedScene}=await resolveStudioAgentSettings(request,{assets,defaults,aspect});
const lighting=applyLightingRackOverrides(settings.lighting,settings.lighting.lightingRacks);
const {unitM}=studioScaleTransform(lighting.scale,Number(prepared.value.physical["radius-mm"]),lighting.table.enabled,lighting.table.relief);
const replaceY=importedSceneSupportY({placement:"replace",table:lighting.table,roomScale:Number(lighting.controls["room-scale"]||3)});
// Finder setup shares the fitted product stage. Stop before exporting a second scene.
if(finderDir) {
  fs.writeFileSync(path.join(finderDir,"finder-studio.json"),JSON.stringify({
    unitM,objectCenter:OBJECT_CENTER,replaceY,settings:request.settings,
    assets:fs.realpathSync(assetFile),modules:path.resolve(turing,"examples/meowdoku/web"),
    chrome:fs.realpathSync(chrome),defaults:fs.realpathSync(defaultsFile)
  }));
  process.exit(0);
}
const {camera}=machinePageCamera({camera:settings.camera,scene:importedScene,unitM,objectCenter:OBJECT_CENTER,aspect,page:phong.machine_page});
const scene=buildStudioScene({lighting,objectSnapshot:prepared.value,
    materials:studioSceneMaterials(assets,prepared.value,lighting),camera,rayOriginM:OBJECT_CENTER,
    shopEmissionProfiles:assets.emitterProfiles,opticsParts:opticsCatalogue(assets.lightTableParts),importedScene});
const {vertices,material_ids,pbr}=scene.fixtures;
const box=phong.machine_page.obj_bounds_m, raw=importedScene.geometryBounds;
const k=(raw.max[0]-raw.min[0])/(box.max[0]-box.min[0]);
const place=p=>importedScene.place(p.map((v,i)=>raw.min[i]+k*(v-box.min[i]))).map((v,i)=>OBJECT_CENTER[i]+v*unitM);
const origin=place([0,0,0]),scale=unitM*importedScene.scale*k;
const info={unitM,origin,scale,objectCenter:OBJECT_CENTER,replaceY,shot:settings.scene.source_asset,
            camera,box,faces:material_ids.length,subjectFaces:importedScene.faces.length,materials:pbr.length/16};
console.log(JSON.stringify({...info,camera:camera.eye_m}));
for(const [name,data] of Object.entries({"stage.f64":new Float64Array(vertices),"rows.i32":new Int32Array(material_ids),
    "stage-pbr.f64":new Float64Array(pbr)}))fs.writeFileSync(file(name),Buffer.from(data.buffer));
fs.writeFileSync(file("stage.json"),JSON.stringify(info,null,2));
