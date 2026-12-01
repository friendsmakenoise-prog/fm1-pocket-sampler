// UI-only navigation. No device, archive, or library access.
export function installWorkspace(root=document){
  const tabs=[...root.querySelectorAll("[data-page]")],tools=root.getElementById("soundTools");
  const activate=(id,focus=false)=>{
    if(!tabs.some(t=>t.dataset.page===id))return;
    for(const t of tabs){const selected=t.dataset.page===id;t.setAttribute("aria-selected",String(selected));t.tabIndex=selected?0:-1;root.getElementById(t.getAttribute("aria-controls")).hidden=!selected;if(selected&&focus)t.focus();}
    tools.hidden=!["samples","synth","device"].includes(id);
  };
  for(const tab of tabs){
    tab.addEventListener("click",()=>activate(tab.dataset.page));
    tab.addEventListener("keydown",e=>{
      const i=tabs.indexOf(tab),n=tabs.length;
      const next={ArrowDown:(i+1)%n,ArrowRight:(i+1)%n,ArrowUp:(i+n-1)%n,ArrowLeft:(i+n-1)%n,Home:0,End:n-1}[e.key];
      if(next!==undefined&&!tabs[next].disabled){e.preventDefault();activate(tabs[next].dataset.page,true);}
    });
  }
  for(const button of root.querySelectorAll("[data-jump]"))button.addEventListener("click",()=>activate(button.dataset.jump,true));
  const tiers=[...root.querySelectorAll("[data-tier]")];
  const setTier=id=>{
    if(!["simple","advanced"].includes(id))return;
    root.body.dataset.view=id;
    for(const t of tiers)t.setAttribute("aria-pressed",String(t.dataset.tier===id));
  };
  for(const t of tiers)t.addEventListener("click",()=>{if(!t.disabled)setTier(t.dataset.tier);});
  setTier("simple");
  activate("projects");
}
