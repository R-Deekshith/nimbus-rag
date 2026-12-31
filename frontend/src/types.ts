export interface HealthResponse {
  status:string; app:string;
  components:{
    sqlite?:boolean;
    vector_store?:{available:boolean;backend:string;vectors:number};
    embedding_model?:{configured:boolean;installed:boolean;model:string;loaded:boolean};
    ollama?:{available:boolean;model:string};
    google_drive?:{credentials_present:boolean;root_folder_configured:boolean};
    ocr?:{enabled:boolean};
  };
  counts:{documents:number;indexed_documents:number;chunks:number};
  warnings:string[];
}
export interface SourceReference {page:number|null;section:string|null;chunk_index:number}
export interface SourceDocument {
  source_id:string;doc_id:string;file_name:string;folder_path:string;source:string;
  web_view_link:string|null;references:SourceReference[];
}
export interface AskResponse {
  answer:string;sources:SourceDocument[];retrieved_chunks:Record<string,unknown>[];
  retrieval:Record<string,unknown>;cached:boolean;
}
export interface DocumentItem {
  file_name:string;source:string;folder_path:string;status:string;page_count:number|null;
  indexed_at:string|null;modified_time:string|null;web_view_link:string|null;
  is_archived:boolean;is_restricted:boolean;
}
export interface DocumentsResponse {
  documents:DocumentItem[];counts:{documents:number;indexed_documents:number;chunks:number};
}
export interface SyncResult {
  sync_id:string;source:string;files_discovered:number;files_added:number;files_updated:number;
  files_renamed:number;files_deleted:number;files_promoted:number;files_skipped:number;
  processing_failures:number;chunks_created:number;
  details:{file?:string;action?:string;chunks?:number;reason?:string;error?:string}[];
}
export interface SyncRun {
  sync_id:string;started_at:string;finished_at:string|null;status:string;source:string|null;
  files_discovered:number;files_added:number;files_updated:number;files_renamed:number;
  files_deleted:number;files_skipped:number;processing_failures:number;chunks_created:number;
}
export interface SyncHistoryResponse {syncs:SyncRun[]}
export type ChatMessage={id:string;role:"user"|"assistant";content:string;response?:AskResponse;failed?:boolean};