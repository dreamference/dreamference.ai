(function(){var r=document.documentElement,k="df-theme",s=null;try{s=localStorage.getItem(k)}catch(e){}
function meta(){var m=document.querySelector('meta[name=color-scheme]');if(m)m.content=r.dataset.theme==="dark"?"dark":"light"}
if(s==="dark"){r.dataset.theme="dark";meta()}
function cur(){return r.dataset.theme==="dark"?"dark":"light"}
function sync(){var b=document.querySelector(".theme");if(b)b.setAttribute("aria-pressed",cur()==="dark")}
document.addEventListener("DOMContentLoaded",function(){meta();sync()});
document.addEventListener("click",function(e){if(!e.target.closest(".theme"))return;
var d=cur()==="dark"?"light":"dark";r.dataset.theme=d;meta();try{localStorage.setItem(k,d)}catch(x){}sync()})})();
