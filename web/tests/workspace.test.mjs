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
 const tools=el("soundTools"),jump=el("jump",{jump:"library"}),root={getElementById:id=>nodes.get(id),querySelectorAll:s=>s==="[data-page]"?tabs:[jump]};
 installWorkspace(root);assert.equal(nodes.get("page-projects").hidden,false);assert.equal(tools.hidden,true);
 tabs[1].events.click();assert.equal(nodes.get("page-samples").hidden,false);assert.equal(nodes.get("page-projects").hidden,true);assert.equal(tools.hidden,false);
 tabs[1].events.keydown({key:"ArrowDown",preventDefault(){}});assert.equal(nodes.get("page-drums").hidden,false);assert.equal(tools.hidden,true);assert.ok(tabs[2].focused);
 jump.events.click();assert.equal(nodes.get("page-library").hidden,false);assert.ok(tabs[4].focused);
 tabs[5].events.click();assert.equal(tools.hidden,false);assert.equal(pages.filter(p=>!nodes.get("page-"+p).hidden).length,1);
});
