## Windows and archives
- User checkout is Documents/C3X (Windows PowerShell 5.1; Python 3.12 venv
  already initialized as of e5700aac). Give PowerShell only when the user
  must run something locally; every snippet starts from a fresh shell and
  locates Documents via GetFolderPath('MyDocuments'). Do not reset or clean
  the checkout. Keep external engine/model bytes out of Git.
- If needed and accessible, inspect Google Drive Computers/current
  computer/Documents/C3X. Do not assume local files are synced.
- Retired code: audit call sites, tests and replacement; preserve original
  bytes plus source commit, relative path and SHA-256 in My Drive/C3X
  archive; verify readback; only then remove the retired Git path and
  re-test. No deletion merely because old or a failed research result.
- Four-line handoff: completed / next / hold / user action. Report blockers
  and distinguish actual results from plans. Read this document on handoff.

Keep these rules across chats. Do not invent access, tests, artifacts or
background work.
