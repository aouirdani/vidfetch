import {test} from "node:test";
import assert from "node:assert/strict";
import { SecureDownloadClient } from "../src/lib/secure-client";
import {transferMode,applyTransferPreference,TRANSFER_PREFERENCE_SECONDS} from "../src/lib/transfer-mode";

test("direct is opt-in only, preference expires after seven days, popup reverses it",()=>{
  assert.equal(transferMode(""),"popup");
  assert.equal(transferMode("other=direct; vidfetch-transfer-mode=unknown"),"popup");
  assert.equal(transferMode("vidfetch-transfer-mode=directly"),"popup");
  assert.equal(transferMode("other=x; vidfetch-transfer-mode=direct"),"direct");
  const oldWindow=Object.getOwnPropertyDescriptor(globalThis,"window"),oldDocument=Object.getOwnPropertyDescriptor(globalThis,"document");
  let written="";
  const location={origin:"https://vidfetch.app",pathname:"/",search:"?transfer=direct"};
  Object.defineProperty(globalThis,"window",{value:{location},configurable:true});
  Object.defineProperty(globalThis,"document",{value:{set cookie(value:string){written=value;}},configurable:true});
  try{
    applyTransferPreference();assert.match(written,/^vidfetch-transfer-mode=direct;/);assert.match(written,/Max-Age=604800; Path=\/; Secure; SameSite=Lax$/);assert.equal(TRANSFER_PREFERENCE_SECONDS,604800);
    location.search="?transfer=popup";applyTransferPreference();assert.match(written,/^vidfetch-transfer-mode=popup;/);
    Object.assign(location,{origin:"https://recette.vidfetch.app",pathname:"/",search:"?transfer=direct"});applyTransferPreference();assert.match(written,/^vidfetch-transfer-mode=direct;/);
    for(const [origin,pathname,search]of [["https://vidfetch.app","/","?transfer=unknown"],["https://other.example","/","?transfer=direct"],["https://vidfetch.app","/fr","?transfer=direct"]]){
      Object.assign(location,{origin,pathname,search});written="";applyTransferPreference();assert.equal(written,"");
    }
  }finally{
    if(oldWindow)Object.defineProperty(globalThis,"window",oldWindow);else Reflect.deleteProperty(globalThis,"window");
    if(oldDocument)Object.defineProperty(globalThis,"document",oldDocument);else Reflect.deleteProperty(globalThis,"document");
  }
});

test("the recipe popup API retains same-origin Access cookies", async () => {
  const recipe = "https://recette.vidfetch.app";
  const previous = Object.getOwnPropertyDescriptor(globalThis, "window");
  Object.defineProperty(globalThis, "window", { configurable: true, value: { location: { origin: recipe } } });
  try {
    for (const [origin, credentials] of [[recipe, "same-origin"], ["https://dl.vidfetch.app", "omit"]]) {
      let actual: RequestCredentials | undefined;
      const client = new SecureDownloadClient(origin, fetch, async (_input, init) => {
        actual = init?.credentials;
        return new Response();
      });
      client.grant = async () => "test-grant";
      client.proof = async () => "test-proof";
      await client.request("/api/health");
      assert.equal(actual, credentials);
    }
  } finally {
    if (previous) Object.defineProperty(globalThis, "window", previous);
    else Reflect.deleteProperty(globalThis, "window");
  }
});
