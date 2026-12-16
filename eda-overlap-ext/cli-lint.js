// cli-lint.js - the whole agent-side integration.
//
//   lceda-pro session list
//   lceda-pro invoke --session <id> --timeout 180000 --code-file cli-lint.js
//
// Prints the JSON result of external.figureCheck.lint() on stdout.
// Requires the "图面规范检查" extension to be installed and enabled.
return await external.figureCheck.lint();
