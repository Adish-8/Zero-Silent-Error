# BharatDoc AI

Hackathon-ready Track 3 implementation for zero-silent-error Indian family pension claims.

## Simple structure

```text
backend/
  app/
    main.py       FastAPI endpoints
    models.py     Strict Pydantic data types
    extraction.py Demo dual-pass extraction adapter
    rules.py      Deterministic R-001 to R-007 rules
  tests/          Focused reliability tests
frontend/
  src/
    App.tsx       Reviewer dashboard
    api.ts        Backend API calls
    types.ts      Strict TypeScript models
rules/            Hackathon implementation rules
```

## Document upload API

`POST http://127.0.0.1:8000/documents/upload` accepts a multipart `file` and supports PDF, BMP, DDS,
GIF, ICO, JPEG/JPG, PCX, PNG (including APNG), PPM-family (PBM/PGM/PNM/PFM), TGA, TIFF/TIF, and
WEBP. Multi-page PDFs and multi-frame GIF/TIFF/APNG files are normalized page by page (up to 20
pages/frames); each source image is limited to 25 megapixels, and uploads remain limited to 15 MB.
The backend detects formats from file contents, not the filename or browser MIME type, then converts
supported images to JPEG before sending them to Patram. The former
`POST /cases/upload` route remains as a compatibility alias. Unsupported formats (for example
Office documents, SVG, or HEIC) are rejected with HTTP 415 rather than being silently misread.
This local route requires an authenticated dashboard session and accepts `POST` only; opening its URL
in a browser sends `GET` and therefore returns HTTP 405. A `POST` returning HTTP 401 means sign in
again to establish the session cookie before uploading.

## Run locally on Windows (PowerShell)

Prerequisites: Python 3.11+ and Node.js 20+. Open **two PowerShell terminals**. Keep each
terminal running while you use the app. Quote the project path because it contains spaces.

### 1. Start the backend

In Terminal 1, copy and run:

```powershell
Set-Location "C:\Users\adish\Downloads\Zero silent errors\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Wait until Uvicorn says `Application startup complete`. Leave this terminal open.

### 2. Start the frontend

In Terminal 2, copy and run:

```powershell
Set-Location "C:\Users\adish\Downloads\Zero silent errors\frontend"
npm install
npm run dev
```

Wait for Vite to show its local URL, then open **http://localhost:5173** in your browser.
Use `localhost` (not `127.0.0.1`) for the frontend URL so browser cookie/CORS settings match.

### 3. Sign in

| Role | Username | Password |
| :--- | :--- | :--- |
| User / Clerk | `user` | `demo1234` |
| Admin / Reviewer | `admin` | `admin1234` |

Use the demo scenario buttons to try clean, missing-PPO, blurred, conflicting, and prompt-injection
claims. The API docs are at **http://127.0.0.1:8000/docs**.

### Common PowerShell fixes

- Always start Uvicorn with the project virtual-environment interpreter shown above. Do not run
  `python.exe -m uvicorn ...` directly: that can select system Python (for example
  `C:\Python313\python.exe`) and packages installed under `AppData\Roaming`, which are separate
  from `backend\.venv`.
- The correct pip command is `python -m pip install -r requirements.txt` (or the virtual
  environment command shown above). Do **not** add `-m python` before `-m pip`.
- If you use an executable path containing spaces, quote the entire path, for example:
  `& "C:\Users\adish\Downloads\Zero silent errors\backend\.venv\Scripts\python.exe" -m pip install -r requirements.txt`.
- If startup reports `ModuleNotFoundError: No module named 'sqlalchemy'`, the server is using a
  different Python environment from the one with backend dependencies. From the `backend` directory,
  install and start using that same interpreter:

  ```powershell
  & ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
  & ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
  ```

- If startup reports `ModuleNotFoundError: No module named 'jwt'`, `PyJWT` is missing from the
  interpreter running Uvicorn. From the `backend` directory, install the complete requirements into
  the project environment and use that exact Python for startup:

  ```powershell
  & ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
  & ".\.venv\Scripts\python.exe" -c "import sys, jwt; print(sys.executable); print('PyJWT', jwt.__version__)"
  & ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
  ```

- Keep the backend terminal open while using the dashboard. The frontend's `/api` requests are
  proxied to `http://127.0.0.1:8000`; a stopped backend causes proxy errors rather than an account
  password failure.
- A `GET /auth/me 401 Unauthorized` before logging in is expected: it means there is no existing
  session, so the app should show the sign-in page.
- If `python` is not recognized, install Python 3.11+ and enable **Add Python to PATH**, then open
  a new PowerShell terminal. If `npm` is not recognized, install Node.js 20+ and reopen the terminal.
- To stop either server, press **Ctrl+C** in that server's terminal.

## Optional AI providers

An empty local configuration is at `backend/.env`; copy the template if needed:

```powershell
Copy-Item -NoClobber .env.example .env
```

Edit `backend/.env` from the backend directory. Never commit API tokens. `.env` is ignored by Git.

### Patram 1.5 document extraction (Hugging Face)

The configured Patram model repository is gated and is **not itself a hosted inference API**.
accept the model conditions on [Hugging Face](https://huggingface.co/bharatgenai/Patram1.5-7B),
create your own Hugging Face user access token, and deploy a compatible inference endpoint. The
endpoint must implement an OpenAI-compatible multimodal `POST /v1/chat/completions` interface
(including image inputs). Put the deployed endpoint base URL and your token in `backend/.env`:

```dotenv
HF_ENDPOINT_URL=https://YOUR-ENDPOINT.endpoints.huggingface.cloud/v1
HF_TOKEN=YOUR_HUGGINGFACE_TOKEN
HF_MODEL_ID=bharatgenai/Patram1.5-7B
HF_INFERENCE_PATH=/v1/chat/completions
```

The linked [Colab notebook](https://colab.research.google.com/notebook#scrollTo=fhVyzCbA60V5&fileId=https%3A//huggingface.co/bharatgenai/Patram1.5-7B.ipynb)
does authenticate to Hugging Face and runs a Transformers image-text pipeline inside the Colab
runtime. That proves the notebook can request the gated model when its login succeeds; it does not
expose `/v1/chat/completions` to this backend. The Colab page URL is a notebook UI URL, not an
inference endpoint. To use that runtime, it must separately start an authenticated HTTP server and
expose a reachable HTTPS tunnel URL that implements the API expected above. Do not put the Colab
page URL in `HF_ENDPOINT_URL`.

The client normalizes a deployed service root to its `/v1` API base and accepts a URL that already
ends in `/v1/chat/completions`. Do not use `endpoints.huggingface.co` (the management API), the
Hugging Face model-page URL, or the Playground URL as the inference endpoint. Copy the serving URL
from the details of a running inference deployment.

For the Colab FastAPI route, set `HF_ENDPOINT_URL` to the live tunnel base URL and
`HF_INFERENCE_PATH=/documents/upload`. The adapter sends one rendered page per request as multipart `file`,
with `prompt` and `page_number` fields, then validates the response as the same structured
`ExtractionResult` JSON shown in the extraction prompts above. The route must run Patram for each
prompt and return the extracted JSON; an upload acknowledgement such as
`{"message":"Image received successfully"}` is rejected and cannot create a decision. A route that only accepts `file` must be
updated to accept the prompt and return model output. The path setting is now used to select this
adapter; it does not turn a Gradio/Space page into an inference service.

The tunnel's live `GET /openapi.json` is authoritative: it must list `POST /documents/upload` with
`file`, `prompt`, and `page_number`. A 404 means the running Colab server has not loaded that route;
restart the Colab runtime/server after changing its route (rerunning a cell may leave an older
Uvicorn thread serving the previous app). If the live server still lists only `POST /analyze`, either
deploy the new route or set `HF_INFERENCE_PATH=/analyze` and make that route match the same request
and response contract. `LayerNormKernelImpl not implemented for 'Byte'` is a model-input dtype error:
inspect the processor tensor names/dtypes and cast image pixel tensors to the loaded model's dtype
before `model.generate`.

The upload pipeline renders permitted PDF/image pages, runs two distinct structured extraction
prompts, validates Pydantic output, requires pass agreement and cited high-confidence evidence, then
applies deterministic rules. Missing endpoint configuration returns an explicit error; it never
pretends a sample extraction came from the uploaded file. Hosted endpoint use may incur cost; verify
your Hugging Face plan and endpoint pricing.

### Possible duplicate uploads

After a successful extraction, the backend adds a SHA-256 fingerprint of the uploaded bytes to a
per-user Bloom filter. A possible repeat adds rule `R-009`, sets the case to `SEND_FOR_REVIEW`, and
shows a warning; it never silently rejects the upload or auto-accepts it. Bloom filters can produce
false positives, so reviewers must verify flagged cases. The filter stores only its bit array and
count—not the file or its digest. PostgreSQL deployments persist these filters in
`upload_bloom_filters`; in-memory demo mode loses them when the backend restarts. The sizing targets
10,000 files per user at a nominal 0.5% false-positive rate; higher volume increases that rate.

### Reviewer assistant: local Ollama or OpenAI API

For private/local inference install [Ollama](https://ollama.com/) and run:

```powershell
ollama pull qwen2.5:3b
ollama serve
```

The backend defaults to `AI_CHAT_PROVIDER=ollama`, `http://127.0.0.1:11434`, and `qwen2.5:3b`.
To use the OpenAI API instead, create your own API key at the OpenAI developer platform and configure:

```dotenv
AI_CHAT_PROVIDER=openai
OPENAI_API_KEY=YOUR_OPENAI_API_KEY
OPENAI_MODEL=gpt-4o-mini
```

ChatGPT Free/Plus subscriptions do **not** provide a free API key; OpenAI API access is separate and
may be billable. No key is generated or bundled with this project. The assistant receives deterministic
rule summaries and the question, not raw document OCR or images. If OpenAI is selected, that summary
and question are sent to OpenAI; avoid personal data. The assistant cannot change a decision.

## Demo accounts

| Role | Username | Password |
| :--- | :--- | :--- |
| User / Clerk | `user` | `demo1234` |
| Admin / Reviewer | `admin` | `admin1234` |

Sessions use HttpOnly cookies and are not stored in browser local storage. User accounts can upload and view only their cases; admins can view all cases and confirm overrides. These credentials are for local demo use only.

## API

- `GET /health`
- `POST /cases/evaluate`
- `POST /cases/upload`
- `GET /cases`
- `GET /cases/{id}`
- `POST /cases/{id}/review` — admin decision: accept, send for review, abstain, or request re-upload
- `POST /cases/{id}/assistant` — optional Ollama/OpenAI reviewer helper (admin only)

Swagger UI: `http://localhost:8000/docs`

## Verification

```powershell
cd backend
python -m pytest -q
```

The backend suite includes:
- Rule unit tests
- 30 synthetic case combinations
- FastAPI endpoint/integration tests
- Upload MIME rejection and review-audit coverage

```powershell
cd frontend
npm run build
npm run test:coverage
```

The frontend suite includes reviewer-queue, demo-loading, status, extracted-field,
override validation, and audit confirmation component integration tests.

## Reproducible Track 3 evaluation

The evaluator creates a labeled set of rendered synthetic document bundles; it does not download,
train on, or modify any public benchmark. It includes 49 cases by default: 14 development cases and
35 held-out test cases across clean, blur, skew, low-contrast, missing-PPO, prompt-injection, and
conflicting-PPO conditions. Every generated page is visibly marked synthetic. Handwriting is not
represented yet.

From the backend directory, with `HF_ENDPOINT_URL`, `HF_TOKEN`, and `HF_MODEL_ID` configured in
`.env`, run:

```powershell
python -m evaluation.synthetic_dataset
python -m evaluation.run --split test
```

The runner uses two Patram requests per case. It compares a one-pass, ungated extraction baseline
with the current two-pass extraction plus deterministic R-001–R-008 gate. It writes
`evaluation/results/summary.json` and `evaluation/results/per_example.jsonl`; both generated
directories are ignored by Git. Reported measures include accepted-case precision and coverage,
accepted-answer precision and coverage, field exact-match accuracy, decision accuracy, confusion
counts, unsafe accepts, and per-condition metrics. Per-example output includes field predictions,
field-match flags, citations, and failed rule IDs. The test split is held out; use development data
for any future tuning.

The evaluation exits without writing metrics if Patram returns invalid structured output or a
provider request fails.

This synthetic stress evaluation is not a public benchmark result and must not be presented as one.
Before submission, select any relevant public benchmark, verify its licence and split policy, run
its held-out data without training or tuning on it, and publish per-example results with the
reproducible command. Live Patram model results are not prefilled or inferred from the rule tests.

## Safety and deployment limits

Use synthetic or licensed/public documents only. Never upload real Aadhaar, PAN, bank, or medical
records. The local demo uses in-process sessions; the AWS configuration uses Cognito for sign-in and
PostgreSQL for cases, but this hackathon application is not certified or approved for regulated
personal data. Hosted Patram receives uploaded page images when configured. Check provider access,
retention, and cost terms before use. Raw extraction remains untrusted and cannot override Python rules.

## Docker demo

Create the ignored local environment file once:

```powershell
Copy-Item -NoClobber .\backend\.env.example .\backend\.env
```

Then start the API, local PostgreSQL database, and frontend:

```powershell
docker compose up --build
```

Frontend: `http://localhost:5173`
API: `http://localhost:8000/docs`

The Compose stack is for local development. PostgreSQL uses a local-only password and a named volume;
do not reuse that password outside the local machine.

## AWS ECS/Fargate deployment (infrastructure as code)

The Terraform configuration targets ECS/Fargate in `ap-south-1`, an HTTPS Application Load Balancer
with Cognito sign-in, and private Multi-AZ RDS PostgreSQL. It creates private ECS services, ECR
repositories, Secrets Manager entries, CloudWatch logs, and two NAT gateways. **No AWS resources
have been provisioned by this repository setup.** The deployment script creates billable resources
only after an explicit `PROVISION` confirmation. RDS deletion protection and ALB deletion protection
are enabled.

Before deploying, install AWS CLI v2, Terraform 1.10+, and Docker; configure least-privilege AWS
credentials; own a public domain; and request/validate an ACM certificate for that domain in
`ap-south-1`. The domain must be lowercase. Deploying Multi-AZ RDS and NAT gateways has ongoing AWS
charges.

1. Copy `infra\terraform\production.tfvars.example` to
   `infra\terraform\production.tfvars`, then set the real domain, ACM certificate ARN, and unique
   Cognito domain prefix. Do not commit the resulting file.
2. Create the remote Terraform state bucket (one-time, separately confirmed):

   ```powershell
   .\infra\bootstrap-state.ps1 -BucketName "your-globally-unique-state-bucket"
   ```

   The script enables bucket versioning, encryption, public-access blocking, and a TLS-only bucket
   policy. Keep bucket access restricted: Terraform state contains database and provider secrets.
3. If using a Patram endpoint that requires a token, load the token into the current PowerShell
   process without putting it in a command or file:

   ```powershell
   $secret = Read-Host "Hugging Face token" -AsSecureString
   $env:TF_VAR_hf_token = [System.Net.NetworkCredential]::new("", $secret).Password
   ```

   Patram is optional until a real compatible inference endpoint is available. The project does not
   treat a model card, management URL, or Playground URL as an inference endpoint. Leave the reviewer
   assistant disabled unless you have an API-billed OpenAI key; ChatGPT Free/Plus is not API access.
   If enabling it, set `ai_chat_provider = "openai"` in the ignored tfvars file and similarly set
   `TF_VAR_openai_api_key` securely in the current process.
4. Run the deployment. The script applies foundational resources, then pauses for DNS to be pointed
   to the ALB before it builds and pushes images, runs the Alembic migration once as a one-off Fargate
   task, and enables the ECS services:

   ```powershell
   .\infra\deploy.ps1 -StateBucket "your-globally-unique-state-bucket"
   ```

   The script requires typing `PROVISION` and later `DNS-READY`. If interrupted after infrastructure
   creation, resources can continue to incur charges; review Terraform state and AWS resources before
   retrying. It does not automatically destroy resources or snapshots.
5. Create each user in Cognito through the AWS console or CLI. The user pool is invitation-only and
   requires MFA. Set the server-managed `custom:role` attribute to `admin` for reviewers and `user`
   for clerks; the web client cannot write this attribute. The pool ID is available as
   `terraform output -raw cognito_user_pool_id` from `infra\terraform`.

   ```powershell
   aws cognito-idp admin-create-user --user-pool-id "<pool-id>" `
     --username "reviewer@example.com" `
     --user-attributes Name=email,Value=reviewer@example.com Name=email_verified,Value=true Name=custom:role,Value=admin `
     --region ap-south-1
   ```

   Use `custom:role,Value=user` for a clerk. Never use the local demo credentials in AWS.

Terraform's remote S3 state is encrypted and versioned, but it contains sensitive values. Limit
read/write access to the state bucket and CI/deployer identities; do not upload state, plan files,
`.tfvars`, `.env`, or API credentials to source control or public storage. Remove temporary
`TF_VAR_*` variables after deployment with `Remove-Item Env:TF_VAR_hf_token` and
`Remove-Item Env:TF_VAR_openai_api_key`. Before any real-data use, perform a separate security,
privacy, provider-retention, legal, and regulatory review; this project remains restricted to safe
synthetic or explicitly permitted public documents.

## Submission artefacts

See [SUBMISSION.md](SUBMISSION.md) for the 2-page write-up outline and the 3-minute demo script.

## Hackathon readiness — honest status

This repository is **not yet a complete hackathon submission**, and no result here guarantees a
top ranking. The dashboard's **Synthetic scenario lab** exercises deterministic safety-rule cases;
it does not run Patram. The 30 parameterized tests are rule tests, not 30 licensed benchmark
documents with independently authored image-level ground truth.

| Track requirement | Current status | Needed before claiming completion |
| :--- | :--- | :--- |
| Three-state decisions and reviewer workflow | Implemented for synthetic fixtures | Verify end-to-end with actual model output |
| Patram 1.5 use, OCR 3.0, element parsing, abstention | Configurable endpoint adapter implemented; no live endpoint is configured or verified here | Configure gated [Patram 1.5 model](https://huggingface.co/bharatgenai/Patram1.5-7B), run it on document images, and preserve raw per-example output |
| Public benchmark, licence, held-out test split | Not completed | Select permitted benchmark(s), verify each licence, and keep its test data out of training and threshold tuning |
| Fair baseline and accepted precision vs. coverage | Not measured | Run baseline and gated system on the same held-out items; publish counts, formulas, per-example predictions, and reproducible commands |
| Blur, skew, handwriting, prompt-injection stress data | Rule scenarios only | Add safe synthetic/public documents and independently authored expected field values, with source/licence metadata |
| Up-to-3-minute video | Not recorded | Record a clean case, a failure routed to review/abstention, and a limitations segment |
| Up-to-2-page results write-up | Outline only | Replace the outline in `SUBMISSION.md` with measured results, failures, limitations, and next steps |

Do not present synthetic scenario results as Patram/benchmark scores. Use only synthetic or explicitly
permitted public documents; never upload real Aadhaar, PAN, bank, or medical records.
