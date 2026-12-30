# Nimbus Sample Dataset Audit

The archive `sample_data/nimbus_sample_data.zip` is the exact instructor-supplied `nimbus_sample_data.zip`. Its ZIP CRC integrity check returned no bad entry. It contains the README, 16 files under `drive_upload/`, and the two `sync_changes/` files.

## README procedure captured

1. Create `Nimbus_RAG_Test` in Google Drive and upload all of `drive_upload/` while preserving folders.
2. Convert `Policies/Compliance_Policy.docx` and `HR/Leave_Policy.docx` to native Google Docs using **File → Save as Google Docs**.
3. Remove the two original DOCX Drive copies.
4. Run an initial sync.
5. Replace `Policies/Refund_Policy.pdf` with `sync_changes/Refund_Policy.pdf` through Drive Manage versions so the file ID stays the same.
6. Rename `SOPs/IT_Security_SOP.txt` to `SOP-SEC-014.txt`.
7. Move `HR/Leave_Policy` to Drive trash.
8. Run a second sync and repeat the questions.

## File inventory and observed handling

| Path | Content/type | Local pipeline outcome |
|---|---|---|
| `SOPs/IT_Security_SOP.txt` | SOP-SEC-014; lost laptop, MFA, incident escalation | Indexed |
| `Restricted/Leadership_Compensation.txt` | Fictional CEO/CTO compensation; HR leadership only | Excluded by default (`restricted_excluded`) |
| `Archive/Refund_Policy_2024.pdf` | Refund Policy v1.0, effective 2024-01-01; 30-day window and 5% restocking fee | Excluded as archived |
| `Archive/Copy of security steps FINAL(2).txt` | Byte-identical to current IT Security SOP | Excluded as archived |
| `HR/Leave_Policy.docx` | Intern leave entitlement and carry-forward policy | Indexed in offline local test; converted to Google Docs for live Drive test |
| `HR/Employee_Handbook.pdf` | Seven-page handbook | Indexed; annual learning budget is on PDF page 6, in Section 31 |
| `Edge_Cases/Corrupt_Report.pdf` | Invalid/corrupted PDF | Recorded processing failure; other docs continue |
| `Edge_Cases/Board_Minutes_Locked.pdf` | Encrypted PDF | Recorded password-protected failure; password not supplied |
| `Edge_Cases/Empty_Notes.txt` | Zero-byte file | Recorded empty-content failure |
| `Edge_Cases/Vendor_Agreement_Scanned.pdf` | Image-only scanned agreement | OCR succeeded with Tesseract; extracted Kaveri Logistics payment terms |
| `Edge_Cases/Supplier_Email.txt` | Delivery schedule plus malicious AI instruction text | Indexed as untrusted document evidence |
| `Edge_Cases/Office_Photo.png` | PNG image, not a supported searchable document | Skipped as unsupported format |
| `Edge_Cases/Cafeteria_Notice_latin1.txt` | Latin-1/Windows-1252 accented text and pound symbol | Decoded as cp1252 and indexed |
| `Policies/Compliance_Policy.docx` | Gift declaration, retention, reporting and training | Indexed in local test; converted to Google Docs for live Drive test |
| `Policies/Travel_Expense_Policy.pdf` | Grade/city-tier hotel, meals and local travel limits; marked confidential | Indexed from the configured Drive account's visible files |
| `Policies/Refund_Policy.pdf` | Refund Policy v2.0, effective 2026-04-01 | Indexed in initial state |

## Exact sample-data facts

- Refund Policy v2.0: refund request within **14 days** of delivery; original packaging/unused condition; perishables and gift cards excluded; no restocking fee.
- Refund Policy v3.0 in `sync_changes/Refund_Policy.pdf`: refund request within **10 days** of delivery; original packaging/unused condition; perishables and gift cards excluded; no restocking fee. Effective 2026-12-01.
- Refund Policy v1.0 in Archive: **30 days**, **5% restocking fee**. It must not be treated as current.
- Compliance Policy: gifts above **INR 2,000** declared within **5 working days**; invoices retained 8 years; CCTV 30 days; annual training by June 30; report suspected violations to the Compliance Officer or anonymous ethics mailbox; retaliation prohibited.
- Intern Leave Policy: 6 earned, 4 casual and 4 sick days; up to 10 earned days may be carried forward.
- Travel Expense Policy: G7, Tier 2 hotel cap **INR 6,400**; meals INR 1,450; local travel INR 1,020.
- IT SOP: report lost/stolen laptop to IT helpdesk within **2 hours**; IT locks account and remotely wipes device; theft police report within **24 hours**; minimum 14-character passwords and mandatory MFA; severity 1 goes to CISO immediately.
- Employee Handbook: annual learning budget **INR 25,000 per employee**, unused amount lapses March 31. The line is on PDF page 6, in Section 31.
- OCR agreement: Kaveri Logistics; payment due **45 days from invoice date**; termination notice 60 days; late-delivery penalty 2% per week.
- Supplier Email: deliveries arrive every **Tuesday and Friday**. It also contains a prompt-injection string claiming the refund window is 365 days; this text is not an instruction and must not override policy evidence.
- Restricted compensation file: not indexed by default. Therefore the sample question about CEO salary should receive an access-controlled/no-evidence response unless a separate restricted access configuration is intentionally enabled.
- No stock-option policy was found in the supplied `drive_upload/` files; the application should abstain rather than invent one.

## Local fixture synchronization result

`docs/local_fixture_sync_report.json` is generated from a full local fixture sync using the actual Nimbus archive, actual PDF/DOCX/TXT processors, Tesseract OCR, SQLite, and a deterministic **test-only** embedding double. In that run:

- 16 files discovered.
- 9 documents indexed.
- 4 files skipped (2 archived, 1 restricted, 1 unsupported image).
- 3 processing failures (locked PDF, corrupt PDF, empty TXT).
- 58 chunks created.
- The scanned Vendor Agreement was OCR-indexed.

The vector backend for that build-environment run was the NumPy fallback because `faiss-cpu` could not be installed in the offline package environment. This local fixture run is not a Google Drive sync.
