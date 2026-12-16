// cli-describe.js - let an agent "read" the page without a screenshot.
//
//   lceda-pro invoke --session <id> --timeout 180000 --code-file cli-describe.js
//
// Returns parts (ref + box + where the body came from), nets and counts, so the
// agent can reason about the schematic structurally instead of visually.
return await external.figureCheck.describe();
