---
name: react-component
description: Build a SmartPDF React component with Bootstrap 5 + SCSS, accessible markup and a Vitest test. Use for any frontend work (Phase 4+).
---

# React component conventions

- Location: `frontend/src/components/<Name>/<Name>.jsx` + `<Name>.test.jsx`
  (+ `_<name>.scss` partial imported from `src/styles/main.scss` if custom styles needed).
- Function components + hooks; data fetching through `src/api/client.js` (axios instance
  using `import.meta.env.VITE_API_BASE_URL`) and custom hooks in `src/hooks/`.
- Bootstrap utility classes first; custom SCSS uses Bootstrap variables/mixins
  (`@use "bootstrap/scss/functions"` …), never hard-coded hex values outside `_variables.scss`.
- Accessibility: every input has a `<label>`/`aria-label`; live regions (`aria-live="polite"`)
  for status and new chat messages; buttons have discernible text.
- Errors from the API arrive as `{error:{code,message}}` – surface `message` to the user.
- Tests: Vitest + @testing-library/react; mock the API module, assert rendered behaviour.
