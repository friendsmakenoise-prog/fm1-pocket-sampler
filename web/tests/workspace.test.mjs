import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {installWorkspace} from "../workspace.mjs";
const read=n=>readFile(new URL("../"+n,import.meta.url),"utf8");
test("all existing app/editor controls have unique IDs and all workspaces exist",async()=>{
 const html=await read("index.html"),app=await read("app.mjs"),edit=await read("editors.mjs");
 const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(x=>x[1]);assert.equal(ids.length,new Set(ids).size);
 for(const code of [app,edit])for(const m of code.matchAll(/\$\("([^"]+)"\)/g))assert.ok(ids.includes(m[1]),"Missing "+m[1]);
 for(const id of ["projects","samples","drums","synth","library","device"]){assert.ok(ids.includes("page-"+id));assert.ok(ids.includes("tab-"+id));}
 assert.ok(html.includes("Boot-critical write"));assert.ok(html.includes("connect-src 'none'"));
});
test("navigation preserves one workspace, shared transfer controls and keyboard focus",()=>{
 const pages=["projects","samples","drums","synth","library","device"],nodes=new Map();
 const el=(id,dataset={})=>{const x={id,dataset,events:{},attrs:{},hidden:false,disabled:false,addEventListener(k,f){this.events[k]=f;},setAttribute(k,v){this.attrs[k]=v;},getAttribute(k){return this.attrs[k];},focus(){this.focused=true;}};nodes.set(id,x);return x;};
 const tabs=pages.map(id=>{el("page-"+id);const t=el("tab-"+id,{page:id});t.attrs["aria-controls"]="page-"+id;return t;});
 const tools=el("soundTools"),jump=el("jump",{jump:"library"}),simple=el("simple",{tier:"simple"}),advanced=el("advanced",{tier:"advanced"}),root={body:{dataset:{}},getElementById:id=>nodes.get(id),querySelectorAll:s=>s==="[data-page]"?tabs:s==="[data-tier]"?[simple,advanced]:[jump]};
 installWorkspace(root);assert.equal(root.body.dataset.view,"simple");advanced.events.click();assert.equal(root.body.dataset.view,"advanced");assert.equal(advanced.attrs["aria-pressed"],"true");simple.disabled=true;simple.events.click();assert.equal(root.body.dataset.view,"advanced");simple.disabled=false;simple.events.click();assert.equal(root.body.dataset.view,"simple");assert.equal(nodes.get("page-projects").hidden,false);assert.equal(tools.hidden,true);
 tabs[1].events.click();assert.equal(nodes.get("page-samples").hidden,false);assert.equal(nodes.get("page-projects").hidden,true);assert.equal(tools.hidden,false);
 tabs[1].events.keydown({key:"ArrowDown",preventDefault(){}});assert.equal(nodes.get("page-drums").hidden,false);assert.equal(tools.hidden,true);assert.ok(tabs[2].focused);
 jump.events.click();assert.equal(nodes.get("page-library").hidden,false);assert.ok(tabs[4].focused);
 tabs[5].events.click();assert.equal(tools.hidden,false);assert.equal(pages.filter(p=>!nodes.get("page-"+p).hidden).length,1);
});

test("two detail levels retain safety and all essential workflow controls",async()=>{
 const html=await read("index.html"),css=await read("style.css"),app=await read("app.mjs");
 assert.ok(html.includes('body data-view="simple"'));assert.ok(html.includes('data-tier="advanced"'));assert.ok(css.includes('body[data-view=simple] [data-advanced]'));
 for(const id of ["completeSave","songRecall","projectSounds","sampleSave","drumRestore","synthSave","restoreSample","library","connect","globalActivity"])assert.ok(html.includes('id="'+id+'"'));
 assert.ok(html.includes('class="caution">Boot-critical write'));assert.ok(app.includes('[data-page],[data-jump],[data-tier]'));
});

test("global connection remains outside workspaces and new editor retains unique controls",async()=>{const h=await read("index.html"),one=await read("one-shot.mjs");const dock=h.slice(h.indexOf('class="device-dock"'),h.indexOf('class="source-strip"'));for(const id of ["access","in","out","connect","disconnect","inventory","progress","deviceInfo"])assert.ok(dock.includes('id="'+id+'"'));assert.equal([...h.matchAll(/data-pad="\d+"/g)].length,16);for(const m of one.matchAll(/\$\("([^"]+)"\)/g))assert.ok(h.includes('id="'+m[1]+'"'),m[1]);});
