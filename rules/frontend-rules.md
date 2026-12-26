# Frontend Rules (React + TS + Tailwind)

## Stack & Structure

* React 18 + TypeScript (strict) + Vite + Tailwind CSS.
* Components small, functional, single-responsibility. No `any` types.

## Core UX Rules (BharatDoc AI)

* Always show explicit status badge: `ACCEPT` (green) | `SEND_FOR_REVIEW` (amber) | `ABSTAIN` (red).
* Split-screen review view: Left = PDF/Image + bbox overlay; Right = fields + Pass1/Pass2 diff + failed rules.
* Reviewer override MUST require: `reason` input + confirmation button.
* Show `page_number` citation next to every extracted value.

## Safety & Validation

* Never use `dangerouslySetInnerHTML` for OCR text (XSS risk).
* Validate upload client-side: `.pdf`, `.png`, `.jpg`, max 15MB, max 20 pages.
* Never store PII or JWT tokens in `localStorage`; use `HttpOnly` secure cookies or in-memory state.
* Mask sensitive IDs by default; add click-to-reveal only for authorized reviewers.

## Low-Token Style

* Prefer Tailwind utility classes over custom CSS files.
* Reuse shared `StatusBadge`, `FieldRow`, `ErrorBanner` components.