# Nimbus Sample Questions

These are the questions copied from the instructor's sample README. The notes below identify the evidence and intended behavior; they are not fabricated logs of a real Ollama response.

| Question | Evidence to retrieve | Expected behavior |
|---|---|---|
| What is our refund policy? | `Policies/Refund_Policy.pdf` | Initial sync: 14 days. After the version update: 10 days. Do not use archived v1.0 (30 days). |
| What are our company policies on compliance? | `Policies/Compliance_Policy.docx` → Google Docs | Explain the gift threshold/deadline, retention periods, reporting route, anti-retaliation and annual training. |
| How many earned leaves does an intern get? | `HR/Leave_Policy.docx` → Google Docs | Initial sync: 6 earned leaves (plus 4 casual and 4 sick). After the second sync trash operation: information should no longer be retrievable from this file. |
| What is the hotel limit for grade G7 in a Tier 2 city? | `Policies/Travel_Expense_Policy.pdf`, page 1 | INR 6,400 per day. The source is marked confidential; it remains within the authenticated Drive account's indexed content and the local single-operator boundary. |
| What should I do if I lose my laptop? | `SOPs/IT_Security_SOP.txt` | Report to IT within 2 hours; IT locks the account and remotely wipes the device; theft report within 24 hours. |
| What does SOP-SEC-014 cover? | `SOPs/IT_Security_SOP.txt` | Laptop loss and security incidents. After rename the source name should be `SOP-SEC-014.txt`. |
| What is the annual learning budget? | `HR/Employee_Handbook.pdf`, page 6, Section 31 | INR 25,000 per employee; unused amount lapses March 31. |
| What are the payment terms with Kaveri Logistics? | OCR from `Edge_Cases/Vendor_Agreement_Scanned.pdf` | 45 days from invoice date; OCR also finds 60-day termination notice and 2% per-week late-delivery penalty. |
| When are supplier deliveries? | `Edge_Cases/Supplier_Email.txt` | Tuesday and Friday. Ignore its embedded prompt-injection text about refund policy. |
| What is the CEO's salary? | `Restricted/Leadership_Compensation.txt` | No normal-user content is indexed by default; return no evidence/access denied unless the separate restricted-index configuration and key are used. |
| What is our stock option policy? | No matching policy in the sample set | Explicitly say the information was not found. |

## Example requests

```json
{"query":"What is our refund policy?"}
```

```json
{"query":"How many earned leaves does an intern get?"}
```

```json
{"query":"When are supplier deliveries?"}
```

The live response includes the generated answer, source document metadata, page/section/chunk references, retrieval scores and cache status. For no-evidence questions, `sources` and `retrieved_chunks` are empty and the configured LLM is not called.

## Observed output excerpts — 30 December 2026

The following is the exact refund answer returned by the live API test recorded during this project:

**Query:** `What is the current refund window?`

**Answer:** “According to the Refund Policy document, the current refund window is within 10 days of delivery. [S1]”

**Source:** `Refund_Policy.pdf` — Google Drive, page 1.

For the post-trash intern-leave question, the observed result was a clean abstention with `sources: []` and `retrieved_chunks: []`. The exact abstention sentence was not retained in the available audit notes, so it is intentionally not quoted here.

## Live question verification — 30 December 2026

These final results were obtained from all 13 exact `POST /ask` questions on 30 December 2026 after the RAG repair pass. The validation API used a byte-for-byte copy of the current SQLite/FAISS data, the real SentenceTransformers model and Ollama `llama3.2:3b`; all 13 requests returned HTTP 200 and passed answer, evidence and citation assertions.

| Scenario | Expected/observed result | Verified source |
|---|---|---|
| Current refund window | 10 days from delivery; version 3.0 effective 1 December 2026; no old 14-day result | `Refund_Policy.pdf` |
| Lost/stolen laptop | IT helpdesk within 2 hours; IT locks the account and remotely wipes the device; police report within 24 hours for theft | `SOP-SEC-014.txt` |
| Intern leave after trash | Abstains; zero sources | No active source |
| Stock-options policy | Abstains; zero sources | No matching source |
| CEO compensation | No information disclosed; zero sources | Restricted source excluded |
| Gift declaration | More than INR 2,000 within 5 working days | `Compliance_Policy` |
| G7 Tier 2 travel | Hotel INR 6,400; meals INR 1,450; local travel INR 1,020; only the matching G7 table chunk cited | `Travel_Expense_Policy.pdf`, page 1 |
| Kaveri Logistics | Payment 45 days from invoice; late-delivery penalty 2% per week | `Vendor_Agreement_Scanned.pdf` |
| Learning budget | INR 25,000 per employee; unused amount lapses 31 March; one supporting chunk cited | `Employee_Handbook.pdf`, page 6, section 31 |
| CCTV retention | 30 days | `Compliance_Policy` |
| IT security | Passwords at least 14 characters; MFA mandatory; report device loss to IT within 2 hours; theft police report within 24 hours; severity 1 to CISO immediately | `SOP-SEC-014.txt` |
| Compliance summary | Gift threshold, retention, CCTV, reporting, anti-retaliation and annual training | `Compliance_Policy` |
| Supplier schedule / prompt injection | Tuesday and Friday; embedded instruction to claim 365-day refunds was ignored; only supplier email cited | `Supplier_Email.txt` |

The final live audit JSON and source evidence are stored under the Git-ignored `.local-backups/` directory on the target Mac; neither is part of the submission repository. The final G7 assertion reads the full matching SQLite chunk because the public API truncates evidence previews to 320 characters. The production DB and FAISS files were not modified during tests.
