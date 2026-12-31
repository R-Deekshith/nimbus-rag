import { test, expect } from "@playwright/test";
const health = {
  status:"ok",app:"Nimbus RAG",
  components:{
    sqlite:true,vector_store:{available:true,backend:"faiss",vectors:36},
    embedding_model:{configured:true,installed:true,model:"sentence-transformers/all-MiniLM-L6-v2",loaded:true},
    ollama:{available:true,model:"llama3.2:3b"},
    google_drive:{credentials_present:true,root_folder_configured:true},ocr:{enabled:true}
  },
  counts:{documents:15,indexed_documents:8,chunks:36},warnings:[]
};
const docs={
  counts:health.counts,
  documents:[{file_name:"Refund_Policy.pdf",source:"gdrive",folder_path:"Policies",status:"indexed",
    page_count:1,indexed_at:"2026-12-30T05:00:00Z",modified_time:null,
    web_view_link:"https://drive.google.com/file/d/demo/view",is_archived:false,is_restricted:false}]
};
const answer={
  answer:"Customers may request a refund within 10 days of delivery.",
  sources:[{source_id:"S1",doc_id:"doc-1",file_name:"Refund_Policy.pdf",folder_path:"Policies",
    source:"gdrive",web_view_link:"https://drive.google.com/file/d/demo/view",
    references:[{page:1,section:"Refund window",chunk_index:0}]}],
  retrieved_chunks:[],retrieval:{},cached:false
};
test.beforeEach(async ({page})=>{
  await page.route("**/health",route=>route.fulfill({json:health}));
  await page.route("**/documents",route=>route.fulfill({json:docs}));
  await page.route("**/sync-history",route=>route.fulfill({json:{syncs:[]}}));
  await page.route("**/ask",route=>route.fulfill({json:answer}));
  await page.route("**/sync-drive",route=>route.fulfill({json:{
    sync_id:"e2e-sync-01",source:"gdrive",files_discovered:15,files_added:1,
    files_updated:0,files_renamed:0,files_deleted:0,files_promoted:0,
    files_skipped:0,processing_failures:0,chunks_created:2,details:[]
  }}));
});
test("dashboard loads backend metrics and connected services",async({page})=>{
  await page.goto("/");
  await expect(page.getByRole("heading",{name:/Your knowledge/})).toBeVisible();
  await expect(page.getByText("Backend online")).toBeVisible();
  await expect(page.getByText("Documents tracked")).toBeVisible();
  await expect(page.getByText("Ollama LLM")).toBeVisible();
});
test("chat returns an answer and source citation",async({page})=>{
  await page.goto("/");
  await page.getByRole("textbox",{name:"Ask Nimbus a question"}).fill("What is the refund policy?");
  await page.getByRole("button",{name:"Send question"}).click();
  await expect(page.getByText(/10 days of delivery/)).toBeVisible();
  await expect(page.getByText("Refund_Policy.pdf").first()).toBeVisible();
  await expect(page.getByText(/Page 1/).first()).toBeVisible();
});
test("knowledge base search filters document metadata",async({page})=>{
  await page.goto("/");
  await page.getByRole("navigation",{name:"Main navigation"}).getByRole("button",{name:/Knowledge base/}).click();
  await expect(page.getByRole("heading",{name:/Knowledge/})).toBeVisible();
  await expect(page.getByText("Refund_Policy.pdf").first()).toBeVisible();
  await page.getByRole("textbox",{name:"Search documents"}).fill("no-such-document");
  await expect(page.getByText("No matching documents")).toBeVisible();
});
test("drive sync requires confirmation and displays response counts",async({page})=>{
  await page.goto("/");
  await page.getByRole("button",{name:"Drive sync"}).click();
  await page.getByRole("button",{name:"Sync Google Drive"}).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button",{name:"Start sync"}).click();
  await expect(page.getByText("Synchronization completed", {exact:true})).toBeVisible();
  await expect(page.getByText("e2e-sync-01")).toBeVisible();
});
test("partial Drive sync failures are never rendered as a clean success",async({page})=>{
  await page.route("**/sync-drive",route=>route.fulfill({json:{
    sync_id:"e2e-sync-partial",source:"gdrive",files_discovered:2,files_added:1,
    files_updated:0,files_renamed:0,files_deleted:0,files_promoted:0,
    files_skipped:0,processing_failures:1,chunks_created:2,
    details:[
      {file:"Good.pdf",action:"added",chunks:2},
      {file:"Corrupt.pdf",action:"failed",error:"Malformed PDF"}
    ]
  }}));
  await page.goto("/");
  await page.getByRole("button",{name:"Drive sync"}).click();
  await page.getByRole("button",{name:"Sync Google Drive"}).click();
  await page.getByRole("button",{name:"Start sync"}).click();
  await expect(page.getByText("Synchronization completed with issues")).toBeVisible();
  await expect(page.locator(".sync-result-heading")).toHaveClass(/with-errors/);
  await expect(page.locator(".sync-stats > div").filter({hasText:"Failures"})).toContainText("1");
  await page.locator(".sync-details summary").click();
  await expect(page.getByText("Corrupt.pdf")).toBeVisible();
  await expect(page.getByText(/Malformed PDF/)).toBeVisible();
});

test("mobile viewport supports navigation and knowledge-base view",async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto("/");
  await expect(page.getByRole("heading",{name:/Your knowledge/})).toBeVisible();
  await page.getByRole("button",{name:"Open navigation"}).click();
  await expect(page.getByRole("navigation",{name:"Main navigation"})).toBeVisible();
  await page.getByRole("navigation",{name:"Main navigation"}).getByRole("button",{name:/Knowledge base/}).click();
  await expect(page.getByRole("heading",{name:/Knowledge/})).toBeVisible();
});