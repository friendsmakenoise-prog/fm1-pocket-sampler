// Local file imports only. No fetch, URL ingestion or device writes.
export function isFileDrag(dt){return !!dt&&(Array.from(dt.types||[]).includes("Files")||!!dt.files?.length);}
export function guardFileDrops(root){for(const type of ["dragover","drop"])root.addEventListener(type,e=>{if(isFileDrag(e.dataTransfer))e.preventDefault();});}
export function installAudioDrop({zone,input,load,report}){
 const clear=()=>zone.classList.remove("drag-active");
 const enter=e=>{if(!isFileDrag(e.dataTransfer))return;e.preventDefault();if(input.disabled){clear();if(e.dataTransfer)e.dataTransfer.dropEffect="none";return;}zone.classList.add("drag-active");if(e.dataTransfer)e.dataTransfer.dropEffect="copy";};
 zone.addEventListener("dragenter",enter);zone.addEventListener("dragover",enter);
 zone.addEventListener("dragleave",e=>{if(!e.relatedTarget||!zone.contains(e.relatedTarget))clear();});
 zone.addEventListener("drop",e=>{clear();if(!isFileDrag(e.dataTransfer))return;e.preventDefault();e.stopPropagation();if(input.disabled)return;const files=Array.from(e.dataTransfer.files||[]);if(files.length!==1){report("Drop one local audio file at a time.");return;}const f=files[0];input.value="";load(f);});
 input.addEventListener("change",()=>{if(input.disabled)return;const f=input.files?.[0];if(f)load(f);});
}
