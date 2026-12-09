(() => {
"use strict";
const $ = id => document.getElementById(id);
const state = { ws:null, role:null, alias:"", room:"", key:null, salt:null, peerId:null, members:[], visitors:[], ping:null, requestPending:false };
const encoder = new TextEncoder(), decoder = new TextDecoder();
function b64(bytes){return btoa(String.fromCharCode(...new Uint8Array(bytes)));}
function unb64(value){return Uint8Array.from(atob(value),c=>c.charCodeAt(0));}
function hex(bytes){return [...new Uint8Array(bytes)].map(b=>b.toString(16).padStart(2,"0")).join("");}
async function derive(secret,salt){
 const material=await crypto.subtle.importKey("raw",encoder.encode(secret),"PBKDF2",false,["deriveBits"]);
 const bits=await crypto.subtle.deriveBits({name:"PBKDF2",salt:unb64(salt),iterations:250000,hash:"SHA-256"},material,256);
 const key=await crypto.subtle.importKey("raw",bits,{name:"AES-GCM"},false,["encrypt","decrypt"]);
 return {key,verifier:hex(bits)};
}
async function proof(verifier,nonce){
 const raw=Uint8Array.from(verifier.match(/.{2}/g),x=>parseInt(x,16));
 const k=await crypto.subtle.importKey("raw",raw,{name:"HMAC",hash:"SHA-256"},false,["sign"]);
 return hex(await crypto.subtle.sign("HMAC",k,encoder.encode(nonce)));
}
function showError(text){$("loginError").textContent=text;}
function wsUrl(){return (location.protocol==="https:"?"wss://":"ws://")+location.host+"/ws";}
function send(obj){if(!state.ws||state.ws.readyState!==WebSocket.OPEN)throw new Error("Connection is not open.");state.ws.send(JSON.stringify(obj));}
async function connect(action){
 const alias=$("alias").value.trim(), room=$("room").value.trim().toUpperCase(), secret=$("secret").value;
 if(!alias||!room||!secret){showError("Enter alias, room code and shared secret.");return;}
 $("create").disabled=$("join").disabled=true;showError("Connecting securely…");
 state.alias=alias;state.room=room;
 const ws=new WebSocket(wsUrl());state.ws=ws;
 let derived=null, challengeHandled=false;
 ws.onopen=async()=>{
  try{
   if(action==="create"){
    const salt=crypto.getRandomValues(new Uint8Array(16));const salt64=b64(salt);
    derived=await derive(secret,salt64);state.key=derived.key;
    send({action:"create",alias,room,salt:salt64,verifier:derived.verifier});
   }else send({action:"join",alias,room});
  }catch(e){showError(e.message);ws.close();}
 };
 ws.onmessage=async ev=>{
  try{
   const msg=JSON.parse(ev.data);
   if(msg.type==="challenge"&&!challengeHandled){
    challengeHandled=true;state.salt=msg.salt;derived=await derive(secret,msg.salt);state.key=derived.key;
    send({proof:await proof(derived.verifier,msg.nonce)});return;
   }
   await handle(msg);
  }catch(e){console.error("GHOSTLINK event error",e);showError("Could not process a server response. Check the browser console.");}
 };
 ws.onerror=()=>showError("Network connection failed. Check that the server and HTTPS tunnel are running.");
 ws.onclose=()=>{if(state.role){$("connection").textContent="Disconnected";clearInterval(state.ping);}else{$("create").disabled=$("join").disabled=false;}};
}
async function handle(msg){
 if(msg.type==="error"){showError(msg.message);return;}
 if(msg.type==="welcome"){
  state.role=msg.role;state.peerId=msg.peer_id;
  $("login").classList.add("hidden");$("chat").classList.remove("hidden");
  $("roomTitle").textContent=msg.room;$("roleBadge").textContent=msg.role==="member"?"VERIFIED MEMBER":"UNVERIFIED VISITOR";
  if(msg.role==="visitor"){
   $("roleBadge").classList.add("visitorrole");
   $("sendForm").classList.add("hidden");
   $("rosterDetails").classList.add("hidden");
   $("visitorPrivacy").classList.remove("hidden");
   $("chat").classList.add("visitor-mode");
  } else {
   $("roleBadge").classList.remove("visitorrole");
   $("rosterDetails").classList.remove("hidden");
   $("visitorPrivacy").classList.add("hidden");
   $("chat").classList.remove("visitor-mode");
  }
  if(msg.role==="visitor"){
   $("visitorForm").classList.remove("hidden");
   $("visitorText").placeholder="Request permission to join…";
   $("visitorLineDescription").textContent="Send a message to the verified members to request access.";
  } else {
   $("visitorForm").classList.remove("hidden");
   $("visitorText").placeholder="Message visitors…";
   $("visitorLineDescription").textContent="Anonymous messages delivered to unverified visitors.";
  }
  $("connection").textContent="Connected to relay";state.ping=setInterval(()=>{try{send({type:"ping"});}catch{}},5000);return;
 }
 if(msg.type==="roster"){state.members=msg.members||[];state.visitors=msg.visitors||[];renderRoster();return;}
 if(msg.type==="private"){await renderPrivate(msg);return;}
 if(msg.type==="visitor_message"){renderVisitorMessage(msg);return;}
 if(msg.type==="visitor_request"){renderVisitorRequest(msg);return;}
 if(msg.type==="request_sent"){state.requestPending=true;appendVisitorStatus(msg.message);return;}
 if(msg.type==="request_rejected"){state.requestPending=false;appendVisitorStatus(msg.message);return;}
 if(msg.type==="approval_challenge"){
  state.approvalNonce=msg.nonce;state.salt=msg.salt;
  $("approvalForm").classList.remove("hidden");
  $("approvalStatus").textContent="A verified member approved your request. Enter the correct room key to complete verification.";
  $("approvalSecret").focus();return;
 }
 if(msg.type==="approval_failed"){
  state.requestPending=false;$("approvalForm").classList.add("hidden");appendVisitorStatus(msg.message);return;
 }
 if(msg.type==="promoted"){
  state.role="member";state.peerId=msg.peer_id;state.requestPending=false;
  $("roleBadge").textContent="VERIFIED MEMBER";$("roleBadge").classList.remove("visitorrole");
  $("sendForm").classList.remove("hidden");$("visitorPrivacy").classList.add("hidden");
  $("rosterDetails").classList.remove("hidden");$("chat").classList.remove("visitor-mode");
  $("approvalForm").classList.add("hidden");$("visitorText").placeholder="Message visitors…";
  $("visitorLineDescription").textContent="Anonymous messages delivered to unverified visitors.";
  appendVisitorStatus("Access granted. You are now a verified member.");return;
 }
}
function appendVisitorStatus(text){
 const d=document.createElement("div");d.className="visitorStatus";d.textContent=text;$("visitorMessages").append(d);
 $("visitorMessages").scrollTop=$("visitorMessages").scrollHeight;
}
function renderVisitorRequest(msg){
 const empty=$("visitorMessages").querySelector(".empty");if(empty)empty.remove();
 const card=document.createElement("div");card.className="visitorRequest";
 const heading=document.createElement("strong");heading.textContent=msg.alias+" · REQUEST TO JOIN";
 const body=document.createElement("p");body.textContent=msg.text;
 const actions=document.createElement("div");actions.className="requestActions";
 const approve=document.createElement("button");approve.type="button";approve.className="approveRequest";approve.textContent="Approve";
 const reject=document.createElement("button");reject.type="button";reject.className="rejectRequest";reject.textContent="Reject";
 approve.addEventListener("click",()=>{try{send({type:"visitor_decision",visitor_id:msg.visitor_id,decision:"approve"});approve.disabled=reject.disabled=true;card.querySelector(".requestActions").textContent="Approval sent — visitor must enter the correct key."; }catch(e){showError(e.message);}});
 reject.addEventListener("click",()=>{try{send({type:"visitor_decision",visitor_id:msg.visitor_id,decision:"reject"});approve.disabled=reject.disabled=true;card.querySelector(".requestActions").textContent="Request rejected."; }catch(e){showError(e.message);}});
 actions.append(approve,reject);card.append(heading,body,actions);$("visitorMessages").append(card);
}
function renderRoster(){
 $("memberCount").textContent=state.members.length;$("visitorCount").textContent=state.visitors.length;
 $("members").replaceChildren();$("visitors").replaceChildren();
 for(const p of state.members){const d=document.createElement("div");d.className="person";d.innerHTML=`<strong></strong><small>VERIFIED · ONLINE</small>`;d.querySelector("strong").textContent=p.alias+(p.id===state.peerId?" (you)":"");$("members").append(d);}
 for(const p of state.visitors){const d=document.createElement("div");d.className="person";d.innerHTML=`<strong></strong><small>UNVERIFIED · ONLINE</small>`;d.querySelector("strong").textContent=p.alias;$("visitors").append(d);}
 if(!state.visitors.length)$("visitors").innerHTML='<div class="muted">No visitors online</div>';
}
async function renderPrivate(msg){
 const box=document.createElement("div");box.className="bubble";
 if(state.role==="visitor"||!state.key){box.innerHTML='<small>ENCRYPTED PACKET · CIPHERTEXT</small><div class="cipher"></div>';box.querySelector(".cipher").textContent=`IV: ${msg.iv} | DATA: ${msg.ciphertext}`;}
 else{
  try{
   const plain=await crypto.subtle.decrypt({name:"AES-GCM",iv:unb64(msg.iv)},state.key,unb64(msg.ciphertext));
   const data=JSON.parse(decoder.decode(plain));const mine=msg.sender_id===state.peerId;
   if(mine)box.classList.add("mine");
   box.innerHTML="<small></small><div></div>";
   box.querySelector("small").textContent=`${data.sender||"Member"} · ${new Date(data.ts||Date.now()).toLocaleTimeString()}`;
   box.querySelector("div").textContent=data.text||"";
  }catch(e){box.innerHTML='<small>DECRYPTION ERROR</small><div class="cipher"></div>';box.querySelector(".cipher").textContent="Packet authentication failed; message could not be decrypted.";}
 }
 const empty=$("messages").querySelector(".empty");if(empty)empty.remove();$("messages").append(box);$("messages").scrollTop=$("messages").scrollHeight;
}
function renderVisitorMessage(msg){
 const empty=$("visitorMessages").querySelector(".empty");if(empty)empty.remove();
 const d=document.createElement("div");d.className="visitorBubble";d.textContent="A group member: "+msg.text;$("visitorMessages").append(d);
}
async function sendPrivate(text){
 if(state.role!=="member"||!state.key)throw new Error("Only verified members can send private messages.");
 const data=encoder.encode(JSON.stringify({sender:state.alias,text,ts:Date.now()}));
 const iv=crypto.getRandomValues(new Uint8Array(12));
 const encrypted=await crypto.subtle.encrypt({name:"AES-GCM",iv},state.key,data);
 send({type:"private",id:crypto.randomUUID(),iv:b64(iv),ciphertext:b64(encrypted)});
}
$("create").addEventListener("click",()=>connect("create"));
$("join").addEventListener("click",()=>connect("join"));
$("sendForm").addEventListener("submit",async e=>{e.preventDefault();const input=$("message"),text=input.value.trim();if(!text)return;try{await sendPrivate(text);input.value="";}catch(err){showError(err.message);}});
$("visitorForm").addEventListener("submit",e=>{e.preventDefault();const input=$("visitorText"),text=input.value.trim();if(!text)return;try{if(state.role==="visitor"){if(state.requestPending){appendVisitorStatus("Your permission request is already pending.");return;}send({type:"visitor_request",text});}else send({type:"visitor_message",text});input.value="";}catch(err){showError(err.message);}});
$("approvalForm").addEventListener("submit",async e=>{e.preventDefault();const secret=$("approvalSecret").value;if(!secret){$("approvalStatus").textContent="Enter the room key.";return;}try{const derived=await derive(secret,state.salt);state.key=derived.key;send({type:"approval_proof",proof:await proof(derived.verifier,state.approvalNonce)});$("approvalStatus").textContent="Verifying room key…";$("approvalSecret").value="";}catch(err){$("approvalStatus").textContent=err.message;}});

$("leave").addEventListener("click",()=>{clearInterval(state.ping);if(state.ws)state.ws.close();location.reload();});
window.addEventListener("beforeunload",()=>{clearInterval(state.ping);if(state.ws)state.ws.close();});
})();
