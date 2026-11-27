# AGENTS.md
# Invoice Intelligence: Project Instructions for OpenCode

## 1. PROJECT IDENTITY

Project name: Invoice Intelligence

Project type: AI-powered Invoice Information Extraction System.

Project root:
`D:\Desktop\Projects\invoice-extractor`

Workspace parent:
`D:\Desktop\Projects`

This project is being developed as a time-constrained technical assignment.

The objective is to build a working, locally executable application that accepts multipage invoice PDFs, extracts structured invoice information using Google's Gemini API, and allows users to trace extracted values back to their original locations through interactive bounding boxes.

The application must be simple to understand, easy to demonstrate, and reliable enough for a technical evaluation.

This is an MVP, not an enterprise document-processing platform.

---

## 2. PRIMARY OBJECTIVES

The application must provide the following capabilities:

### 2.1 Document Upload
- Upload PDF invoices through a browser interface.
- Support multipage documents.
- Target normal documents containing 5–10 pages.
- Validate uploaded files.
- Display upload and processing status.
- Handle invalid or corrupted documents gracefully.

### 2.2 Invoice Information Extraction
Extract structured invoice information, including:

- Invoice number.
- Invoice date.
- Due date.
- Seller information.
- Buyer information.
- Seller GSTIN.
- Buyer GSTIN.
- Seller PAN.
- Buyer PAN.
- Billing and shipping addresses.
- Line items.
- HSN/SAC codes.
- Quantities.
- Unit prices.
- Discounts.
- Taxable values.
- CGST.
- SGST.
- IGST.
- Cess.
- Tax percentages.
- Subtotal.
- Total tax.
- Grand total.
- Amount in words.
- Place of supply.
- Reverse charge.
- Purchase order number.
- Payment terms.
- Currency.

Do not assume all invoices contain every field.

### 2.3 Source Traceability
Every extracted field should have associated source metadata wherever possible.

The application must support:
- Source page identification.
- Bounding-box coordinates.
- Clickable extracted fields.
- PDF page navigation.
- Visual highlighting of the corresponding document region.

A field without a reliable source match must be marked as ungrounded.

Never fabricate source coordinates.

### 2.4 User Interface
Provide a clean interface with:
- Invoice upload.
- PDF document viewer.
- Extracted information panel.
- Line-item table.
- Interactive bounding boxes.
- Loading and error states.
- Page navigation.

The interface must prioritize usability over decorative design.

---

## 3. NON-NEGOTIABLE PROJECT CONSTRAINTS

### 3.1 Zero-Cost Requirement

The total project budget is ₹0.

Use free and open-source software wherever possible.

Permitted:
- Python.
- FastAPI.
- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- PyMuPDF.
- PDF.js.
- Tesseract OCR.
- Pydantic.
- Official Google Gen AI SDK.
- Other genuinely free open-source dependencies when justified.

AI inference:
- Google Gemini API.
- Free tier only.
- No paid API usage.
- No automatic fallback to paid models.

Before selecting the model ID, verify that the intended model is available through the user's API access and determine its applicable free-tier restrictions.

Never claim that free-tier availability or quotas are unlimited.

If free-tier access is unavailable, stop and report the blocker rather than silently switching to a paid service.

### 3.2 Local Execution

The application must execute entirely on the user's Windows machine except for Gemini API inference and necessary dependency downloads.

Expected local architecture:

Frontend:
`http://localhost:5173`

Backend:
`http://localhost:8000`

These ports are defaults, not absolute requirements. Check availability before starting services.

Do not configure:
- Cloud hosting.
- Production deployment.
- Cloud databases.
- Cloud storage.
- Remote backend services.
- Docker-based deployment.

### 3.3 Privacy

The user has explicitly permitted invoice content to be sent to Google's Gemini API.

However:
- Explain which invoice content is transmitted.
- Keep API keys on the backend.
- Never expose credentials to the frontend.
- Never print API keys.
- Never hardcode credentials.
- Never commit `.env`.
- Include `.env.example` without real credentials.
- Avoid retaining uploaded invoices unnecessarily.
- Do not transmit documents to unrelated services.

### 3.4 Simplicity

Prefer:
- Simple functions.
- Small, focused modules.
- Clear naming.
- Explicit data structures.
- Straightforward REST endpoints.
- Pydantic validation.
- Readable error handling.

Avoid:
- Unnecessary abstractions.
- Complex design patterns.
- Overengineering.
- Excessive dependencies.
- Premature optimization.

---

## 4. TECHNOLOGY STACK

### Backend

Language: Python

Framework: FastAPI

Server: Uvicorn

PDF processing: PyMuPDF

OCR: Tesseract OCR, when available and required

Python OCR integration: pytesseract, if appropriate

AI SDK: Official Google Gen AI Python SDK (`google-genai`)

Validation: Pydantic

### Frontend

Framework: React

Language: TypeScript

Build tool: Vite

Styling: Tailwind CSS

PDF rendering: PDF.js or react-pdf, based on compatibility and implementation simplicity.

### Data exchange

REST API.

JSON response format.

Use a consistent API response contract between frontend and backend.

### Storage

Use temporary local filesystem storage and in-memory processing.

No database is required.

---

## 5. ARCHITECTURAL PRINCIPLES

Keep the application as a modular monolith.

Expected logical architecture:

Frontend:
- Upload interface.
- PDF viewer.
- Extraction results.
- Field selection and highlighting.
- API integration.

Backend:
- API routes.
- Upload validation.
- PDF processing.
- OCR processing.
- Gemini integration.
- Extraction validation.
- Source text matching.
- Bounding-box mapping.

Avoid combining unrelated responsibilities in one large file.

Keep AI extraction, PDF processing, OCR and coordinate matching in separate modules.

Do not introduce microservices.

---

## 6. PDF PROCESSING REQUIREMENTS

The application should handle:

1. Digitally generated PDFs.
2. Scanned PDFs.
3. Hybrid PDFs containing both selectable text and scanned pages.
4. Multipage PDFs.

### Digitally generated PDFs

Use PyMuPDF to:
- Read document metadata.
- Extract page-level text.
- Extract words.
- Retrieve word coordinates.
- Retrieve page dimensions.

Prefer word-level coordinates over block-level coordinates for precise field mapping.

### Scanned PDFs

Use Tesseract OCR.

The expected process:
1. Render the PDF page.
2. Run OCR.
3. Extract recognized text.
4. Retrieve word-level bounding boxes.
5. Preserve page dimensions.
6. Map OCR coordinates to the original PDF coordinate system.

Use appropriate coordinate transformations. Do not assume that rendered image coordinates and PDF coordinates are interchangeable.

### Hybrid PDFs

Evaluate pages independently.

Use native PDF text extraction when sufficient.

Apply OCR only when required.

Avoid unnecessary OCR processing.

### Processing rules

- Preserve page order.
- Use one-based page numbers in API responses.
- Preserve original document dimensions.
- Handle page rotations.
- Handle empty pages.
- Handle unreadable pages.
- Avoid loading unnecessarily large documents entirely into memory.

---

## 7. GEMINI EXTRACTION REQUIREMENTS

Use the official Google Gen AI Python SDK.

Do not use unofficial wrappers without a strong reason.

### Model selection

Do not hardcode an unverified model identifier.

Verify:
- Current Gemini Flash model identifiers.
- API compatibility.
- Structured output support.
- PDF input capabilities.
- Free-tier availability.
- Rate limits and request limitations.

Prefer a currently supported Gemini Flash model that meets the free-tier requirement.

Keep the model identifier configurable through backend settings.

### Extraction strategy

Use Gemini for semantic understanding and information extraction.

Prefer sending extracted page text when it contains sufficient information.

For scanned or layout-dependent content, consider sending rendered pages or appropriate document content to Gemini when necessary.

Avoid sending duplicate content unnecessarily.

For multipage invoices:
- Preserve page boundaries.
- Provide page numbers.
- Maintain document context across pages.
- Handle information that continues between pages.
- Do not treat every page as an independent invoice automatically.

### Structured output

Use a predefined extraction schema.

Use structured output capabilities when supported by the selected model.

Validate all responses using Pydantic.

Handle:
- Invalid JSON.
- Missing keys.
- Unexpected values.
- API errors.
- Rate limits.
- Timeouts.
- Empty responses.

Never assume an LLM response is valid simply because it is syntactically JSON.

### Extraction integrity

Never:
- Invent GSTIN values.
- Invent invoice numbers.
- Invent amounts.
- Calculate missing values and present them as extracted facts.
- Guess missing addresses.
- Confuse seller and buyer details.
- Confuse CGST, SGST and IGST.
- Invent line items.

Use null for missing fields.

Preserve source text where useful.

Distinguish extracted values from derived calculations.

---

## 8. STANDARD EXTRACTION DATA MODEL

Design a normalized JSON structure.

The logical categories should include:

1. invoice_metadata
2. seller
3. buyer
4. line_items
5. tax_details
6. totals
7. additional_information

A representative field structure:

{
  "value": "27ABCDE1234F1Z5",
  "source": {
    "page": 1,
    "bbox": [0.08, 0.22, 0.36, 0.25],
    "status": "matched"
  },
  "confidence": null
}

The example is illustrative only.

### Field rules

- `value`: Extracted value.
- `source.page`: One-based page number.
- `source.bbox`: Normalized coordinates.
- `source.status`: Grounding status.
- `confidence`: Optional model-provided confidence metadata.

A missing value should have:
- `value: null`
- `source.status: "not_found"`

An extracted but unmatched value should have:
- Its extracted value.
- `source.status: "unmatched"`
- No fabricated bounding box.

Keep extraction confidence and source-grounding status conceptually separate.

Do not represent a source match as proof that the extracted semantic value is correct.

### Line items

Represent line items as an array.

Each item should independently support:
- Description.
- HSN/SAC.
- Quantity.
- Unit.
- Rate.
- Discount.
- Taxable amount.
- Tax percentage.
- CGST amount.
- SGST amount.
- IGST amount.
- Total amount.
- Source metadata.

Do not flatten line items into a single text string.

---

## 9. BOUNDING-BOX REQUIREMENTS

This is a core application feature.

Gemini is responsible for identifying semantic values.

PyMuPDF and Tesseract are responsible for providing source text and coordinates.

A backend matching layer must connect these two representations.

### Coordinate convention

Use normalized coordinates:

[x1, y1, x2, y2]

Where:
- x1 = left.
- y1 = top.
- x2 = right.
- y2 = bottom.

All values must be between 0 and 1.

Use coordinates relative to the original page dimensions, not the browser viewport.

### Matching strategy

Implement a matching pipeline that:
1. Receives an extracted field value.
2. Normalizes text for comparison.
3. Searches page-level source text.
4. Identifies matching words.
5. Combines relevant word coordinates.
6. Determines the best matching page.
7. Returns the normalized bounding box.

Normalization may handle:
- Leading and trailing whitespace.
- Repeated spaces.
- Line breaks.
- Common punctuation differences.
- Case differences where appropriate.

Do not remove meaningful characters from GSTINs, PANs, invoice numbers or monetary values.

### Ambiguous matches

If the same value occurs multiple times:
- Evaluate surrounding text.
- Prefer contextually relevant matches.
- Use the field category and neighboring labels.
- Do not blindly choose the first occurrence.

If a reliable match cannot be established:
- Mark the field as unmatched.
- Keep the extracted value visible.
- Do not draw a fabricated highlight.

### Frontend alignment

The frontend must translate normalized coordinates into positions relative to the rendered PDF page.

Bounding boxes must remain aligned when:
- The user zooms.
- The window resizes.
- The page dimensions differ.
- The user navigates between pages.

Account for PDF.js rendering and page rotation.

---

## 10. FRONTEND REQUIREMENTS

Create a clean document-processing interface.

### Main layout

Use a two-panel interface.

Left panel:
- PDF viewer.
- Upload control.
- Page navigation.
- Page number.
- Highlighted bounding boxes.

Right panel:
- Extracted invoice information.
- Seller information.
- Buyer information.
- Line items.
- Tax details.
- Totals.
- Additional fields.

### Interactions

When the user clicks an extracted field:
1. Identify the associated source metadata.
2. Navigate to the correct page.
3. Scroll the document viewer appropriately.
4. Draw a visible highlight.
5. Indicate which field is selected.

When the field has no valid source coordinates:
- Do not navigate to an arbitrary position.
- Explain that a source location could not be identified.

### Visual design

Use:
- Neutral background.
- Consistent spacing.
- Clear typography.
- Subtle borders.
- Readable tables.
- Consistent component styles.

Avoid:
- Excessive animations.
- Unnecessary gradients.
- Decorative elements that reduce readability.
- Overly complicated dashboard layouts.

### UI states

Implement:
- Initial empty state.
- Uploading state.
- Processing state.
- Success state.
- Error state.
- No-extraction state.
- Selected-field state.
- Ungrounded-field state.

Never display fake processing progress or fabricated results.

---

## 11. BACKEND API DESIGN

Keep endpoints simple and RESTful.

Suggested endpoints:

### GET /api/health

Check backend availability.

### POST /api/invoices/upload

Upload and validate an invoice PDF.

### POST /api/invoices/{document_id}/extract

Start extraction for the uploaded invoice.

### GET /api/invoices/{document_id}/results

Retrieve extraction results.

### GET /api/invoices/{document_id}/file

Serve the original PDF to the frontend where appropriate.

These are proposed endpoints. Adjust only when there is a clear implementation benefit.

Avoid unnecessary API complexity.

Use clear HTTP status codes.

Validate all incoming requests.

Provide meaningful error responses.

For the MVP, synchronous processing is acceptable if it remains responsive for normal 5–10-page invoices. Do not add background-job infrastructure without a demonstrated need.

---

## 12. ERROR HANDLING

Handle errors explicitly.

Important cases:

### Document errors
- Invalid PDF.
- Corrupted PDF.
- Empty PDF.
- Password-protected PDF.
- Unsupported format.
- Excessive file size.
- Excessive page count.

### Processing errors
- PyMuPDF failure.
- OCR failure.
- Empty page text.
- Gemini timeout.
- Gemini quota exceeded.
- Invalid API key.
- Malformed model response.
- Schema validation failure.
- Failed coordinate matching.

### Frontend errors
- Backend unavailable.
- Upload interrupted.
- Extraction failure.
- Invalid response structure.
- Missing source metadata.
- PDF rendering failure.

Do not suppress exceptions silently.

Show useful error messages without exposing API keys, stack traces or sensitive implementation details to end users.

Log useful debugging information on the backend.

---

## 13. SECURITY REQUIREMENTS

Although this application is local-only, implement sensible security controls.

- Restrict accepted file types to PDF.
- Validate actual file content where practical.
- Set a reasonable upload-size limit.
- Set a reasonable page-count limit.
- Use safe generated filenames.
- Prevent path traversal.
- Never use user-supplied filenames directly as filesystem paths.
- Store API keys only on the backend.
- Keep `.env` out of Git.
- Do not expose server filesystem paths unnecessarily.
- Clean up temporary files.
- Avoid logging complete invoice contents.
- Avoid unrestricted local filesystem access from API routes.

Do not introduce an elaborate security framework.

---

## 14. TESTING REQUIREMENTS

Testing must focus on actual functionality.

### Backend
- Health endpoint.
- Valid PDF upload.
- Invalid file rejection.
- Multipage processing.
- Text extraction.
- OCR extraction where available.
- Pydantic validation.
- Gemini response validation.
- Coordinate normalization.
- Source-text matching.
- Unmatched field handling.

### Frontend
- Upload interaction.
- API error handling.
- PDF rendering.
- Page navigation.
- Extracted field display.
- Field selection.
- Bounding-box positioning.

### Integration
Verify the entire workflow:

PDF upload
→ PDF processing
→ OCR if necessary
→ Gemini extraction
→ Schema validation
→ Source matching
→ JSON response
→ Frontend rendering
→ Field selection
→ Bounding-box highlighting

Do not claim a test passed unless it was actually executed.

Do not use mock extraction data to claim the real Gemini integration works.

If API access is unavailable, report that limitation explicitly.

---

## 15. DEVELOPMENT AND CODING STANDARDS

### Python
- Use type hints.
- Use Pydantic models.
- Use clear function names.
- Separate API routes from business logic.
- Use appropriate exception handling.
- Avoid unnecessary global mutable state.
- Keep configuration centralized.
- Follow PEP 8 where practical.

### TypeScript
- Use strict typing.
- Define API response interfaces.
- Avoid `any` unless absolutely necessary.
- Keep components focused.
- Separate API calls from UI components.
- Handle loading and error states explicitly.

### General
- Avoid duplicated logic.
- Avoid huge source files.
- Avoid unnecessary dependencies.
- Keep naming consistent.
- Comment complex coordinate transformations and matching logic.
- Prefer maintainable code over clever code.

---

## 16. STRICTLY PROHIBITED IMPLEMENTATIONS

Do not introduce these without explicit approval:

- Paid APIs.
- Paid models.
- Paid OCR.
- Cloud deployment.
- Docker.
- Kubernetes.
- Redis.
- Celery.
- PostgreSQL.
- MongoDB.
- Cloud storage.
- Authentication.
- User management.
- LangChain.
- LangGraph.
- Agentic workflows.
- Microservices.
- Unnecessary analytics.
- Complex document history.
- Unnecessary export functionality.
- Subscription-based UI libraries.

Do not add features merely because they seem interesting.

The objective is to complete the assigned functionality.

---

## 17. EXECUTION WORKFLOW

The project will be developed in controlled phases.

### Phase 0: Environment and architecture inspection
- Inspect workspace.
- Verify dependencies.
- Verify Gemini API readiness.
- Finalize architecture.
- Define schema.
- Identify risks.

### Phase 1: Backend foundation and PDF processing
- Set up FastAPI.
- Implement upload.
- Validate PDFs.
- Extract native PDF text.
- Return page metadata.

### Phase 2: OCR and coordinate extraction
- Integrate Tesseract where needed.
- Extract word-level coordinates.
- Normalize coordinate representation.

### Phase 3: Gemini extraction
- Integrate Gemini.
- Implement extraction prompt.
- Define Pydantic schema.
- Extract invoice information.
- Validate responses.

### Phase 4: Bounding-box mapping
- Match extracted values to source text.
- Retrieve source coordinates.
- Handle ambiguous matches.
- Return source metadata.

### Phase 5: Frontend
- Build upload interface.
- Implement PDF viewer.
- Display structured extraction.
- Implement field-to-PDF navigation.
- Implement highlighting.

### Phase 6: Integration and testing
- Connect all components.
- Verify multipage extraction.
- Test bounding boxes.
- Handle errors.
- Prepare local demonstration.

### Phase discipline

Complete only the phase explicitly requested by the user.

Do not automatically proceed to the next phase.

Before moving to another phase:
1. Summarize completed work.
2. List created and modified files.
3. Report tests actually executed.
4. Identify incomplete functionality.
5. Report blockers.
6. Wait for approval.

---

## 18. COMMUNICATION EXPECTATIONS

The user is developing this application with a strict deadline.

Therefore:

- Be concise but technically precise.
- Avoid lengthy theoretical explanations when implementation is needed.
- Identify blockers immediately.
- Do not ask unnecessary questions.
- Ask when missing information materially affects implementation.
- Never fabricate environment details.
- Never pretend functionality exists when it does not.
- Never hide implementation limitations.
- Explain important technical decisions in understandable language.

When a task is ambiguous, inspect existing code and project instructions first.

If a decision can be made safely from established requirements, proceed without unnecessary questions.

---

## 19. FILE AND WORKSPACE MANAGEMENT

The only intended project root is:

`D:\Desktop\Projects\invoice-extractor`

The workspace parent is:

`D:\Desktop\Projects`

Rules:
- Keep all application files inside the project root.
- Do not create unrelated files in the parent directory.
- Do not modify files outside the project root unless explicitly approved.
- Inspect files before modifying them.
- Never delete user files without permission.
- Never overwrite existing work without inspecting it.
- Keep `.env` private.
- Maintain `.gitignore`.
- Keep documentation updated.

Do not assume the directory is empty.

---

## 20. FINAL DEFINITION OF SUCCESS

The project is successful when a user can:

1. Open the application locally.
2. Upload a multipage invoice PDF.
3. Process the invoice using Gemini.
4. View structured invoice information.
5. See seller and buyer GSTIN information where present.
6. View extracted line items and tax details.
7. Click an extracted field.
8. Navigate to its source page.
9. See the corresponding source region highlighted.
10. Understand when a field could not be reliably grounded.

The application must run locally without paid infrastructure.

Prioritize a complete, working, demonstrable workflow over unnecessary features.

END OF PROJECT INSTRUCTIONS.