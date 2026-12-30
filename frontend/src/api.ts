import type {AskResponse,DocumentsResponse,HealthResponse,SyncHistoryResponse,SyncResult} from "./types";
const configuredBase=(import.meta.env.VITE_API_BASE_URL as string|undefined)?.trim()??"";
const API_BASE=configuredBase.replace(/\/+$/,"");
function endpoint(path:string){return `${API_BASE}${path}`;}
async function request<T>(path:string,init:RequestInit={},timeoutMs=20000):Promise<T>{
  const controller=new AbortController();const timeout=window.setTimeout(()=>controller.abort(),timeoutMs);
  try{
    const response=await fetch(endpoint(path),{...init,signal:controller.signal,headers:{Accept:"application/json",...(init.body?{"Content-Type":"application/json"}:{}),...init.headers}});
    const raw=await response.text();let payload:unknown;
    try{payload=raw?JSON.parse(raw):{};}catch(error){throw new Error("The server returned an unreadable response.", { cause: error });}
    if(!response.ok){
      const detail=typeof payload==="object"&&payload!==null&&"detail" in payload?String((payload as {detail:unknown}).detail):`Request failed (HTTP ${response.status}).`;
      throw new Error(detail);
    }
    return payload as T;
  }catch(error){
    if(error instanceof DOMException&&error.name==="AbortError")throw new Error("The request timed out. Check the backend and try again.", { cause: error });
    if(error instanceof TypeError)throw new Error("Cannot reach Nimbus RAG. Check that the backend is running.", { cause: error });
    throw error;
  }finally{window.clearTimeout(timeout);}
}
function isRecord(value:unknown):value is Record<string,unknown>{return typeof value==="object"&&value!==null&&!Array.isArray(value);}
export async function getHealth():Promise<HealthResponse>{
  const data:unknown=await request("/health");
  if(!isRecord(data)||typeof data.status!=="string"||!isRecord(data.components)||!isRecord(data.counts))throw new Error("Health response does not match the Nimbus API contract.");
  return data as unknown as HealthResponse;
}
export async function getDocuments():Promise<DocumentsResponse>{
  const data:unknown=await request("/documents");
  if(!isRecord(data)||!Array.isArray(data.documents)||!isRecord(data.counts))throw new Error("Knowledge-base response does not match the Nimbus API contract.");
  return data as unknown as DocumentsResponse;
}
export async function getSyncHistory():Promise<SyncHistoryResponse>{
  const data:unknown=await request("/sync-history");
  if(!isRecord(data)||!Array.isArray(data.syncs))throw new Error("Sync-history response does not match the Nimbus API contract.");
  return data as unknown as SyncHistoryResponse;
}
export async function askQuestion(query:string):Promise<AskResponse>{
  const data:unknown=await request("/ask",{method:"POST",body:JSON.stringify({query,top_k:6})},150000);
  if(!isRecord(data)||typeof data.answer!=="string"||!Array.isArray(data.sources))throw new Error("Answer response does not match the Nimbus API contract.");
  return data as unknown as AskResponse;
}
export async function syncDrive():Promise<SyncResult>{
  const data:unknown=await request("/sync-drive",{method:"POST",body:"{}"},180000);
  const numericFields=[
    "files_discovered","files_added","files_updated","files_renamed","files_deleted",
    "files_promoted","files_skipped","processing_failures","chunks_created"
  ] as const;
  if(!isRecord(data)||typeof data.sync_id!=="string"||!data.sync_id.trim()||
    typeof data.source!=="string"||!data.source.trim()||
    numericFields.some((field)=>typeof data[field]!=="number"||
      !Number.isFinite(data[field])||(data[field] as number)<0)||
    !Array.isArray(data.details)){
    throw new Error("Sync response does not match the Nimbus API contract.");
  }
  return data as unknown as SyncResult;
}
