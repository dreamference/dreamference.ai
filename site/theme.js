(function(){
  var r=document.documentElement,k="df-theme",kl="df-lang",s=null,sl=null;
  r.classList.add("js");
  try{s=localStorage.getItem(k);sl=localStorage.getItem(kl)}catch(e){}
  function meta(){var m=document.querySelector("meta[name=color-scheme]");if(m)m.content=r.dataset.theme==="dark"?"dark":"light"}
  if(s==="dark"){r.dataset.theme="dark";meta()}
  var langs=["zh","hi","es","ar","fr","bn","pt","id","ur","ru","de","ja","pcm","mr","vi","te","sw","ha","tr"];
  var slugs={"/":1,"/ragon/":1,"/research/":1,"/company/":1,"/news/":1,"/careers/":1,"/legal/imprint/":1,"/legal/privacy/":1};
  if(r.lang==="en"&&sl&&langs.indexOf(sl)!==-1){
    var p=location.pathname.replace(/index\.html$/,"");
    if(p.slice(-1)!="/")p+="/";
    if(slugs[p]){location.replace("/"+sl+p+location.search+location.hash);return}
  }
  function cur(){return r.dataset.theme==="dark"?"dark":"light"}
  function syncTheme(){var b=document.querySelector(".theme");if(b)b.setAttribute("aria-pressed",cur()==="dark")}
  document.addEventListener("DOMContentLoaded",function(){
    meta();syncTheme();
    var h=document.querySelector("header.site"),w=h&&h.querySelector(".wrap"),br=h&&h.querySelector(".brand"),bar=h&&h.querySelector(".bar"),tog=h&&h.querySelector(".menu-toggle");
    var need=0;
    function setOpen(o){if(!h||!tog)return;h.classList.toggle("is-open",o);tog.setAttribute("aria-expanded",o?"true":"false")}
    function measure(){
      if(!h||!w||!br||!bar)return;
      h.setAttribute("data-measuring","1");
      var cs=getComputedStyle(w),gap=parseFloat(cs.columnGap||cs.gap)||16;
      need=Math.ceil(br.getBoundingClientRect().width+gap+bar.getBoundingClientRect().width);
      h.removeAttribute("data-measuring");
    }
    function syncBar(){
      if(!h||!w)return;
      if(!need)measure();
      var cs=getComputedStyle(w),pad=(parseFloat(cs.paddingLeft)||0)+(parseFloat(cs.paddingRight)||0);
      var avail=Math.floor(w.clientWidth-pad),comp=need>avail;
      h.classList.toggle("is-compact",comp);
      h.setAttribute("data-ready","1");
      if(!comp&&h.classList.contains("is-open"))setOpen(false);
    }
    measure();syncBar();
    if(document.fonts&&document.fonts.ready)document.fonts.ready.then(function(){measure();syncBar()});
    if(typeof ResizeObserver==="function"){new ResizeObserver(syncBar).observe(h)}else{window.addEventListener("resize",syncBar)}
    if(tog)tog.addEventListener("click",function(){setOpen(!h.classList.contains("is-open"))});
    var lm=document.querySelector("details.lang");
    if(lm){
      var sum=lm.querySelector("summary"),links=[].slice.call(lm.querySelectorAll(".lang-list a"));
      links.forEach(function(a){
        a.addEventListener("click",function(){try{localStorage.setItem(kl,a.getAttribute("data-lang"))}catch(x){}});
      });
      lm.addEventListener("keydown",function(e){
        var keys={ArrowDown:1,ArrowUp:-1,Home:"f",End:"l"};
        if(!(e.key in keys))return;
        if(!lm.open&&(e.key==="ArrowDown"||e.key==="ArrowUp")){e.preventDefault();lm.open=true;(e.key==="ArrowDown"?links[0]:links[links.length-1]).focus();return}
        if(!lm.open)return;
        e.preventDefault();
        var items=[sum].concat(links),at=items.indexOf(e.target);
        var tgt=keys[e.key]==="f"?links[0]:keys[e.key]==="l"?links[links.length-1]:items[(at+keys[e.key]+items.length)%items.length];
        if(tgt)tgt.focus();
      });
    }
    document.addEventListener("keydown",function(e){
      if(e.key!=="Escape")return;
      if(lm&&lm.open){lm.open=false;lm.querySelector("summary").focus()}
      else if(h&&h.classList.contains("is-open")){setOpen(false);if(tog)tog.focus()}
    });
  });
  document.addEventListener("click",function(e){
    var lm=document.querySelector("details.lang");
    if(lm&&lm.open&&!lm.contains(e.target))lm.open=false;
    if(!e.target.closest(".theme"))return;
    var d=cur()==="dark"?"light":"dark";r.dataset.theme=d;meta();try{localStorage.setItem(k,d)}catch(x){}syncTheme();
  });
})();
