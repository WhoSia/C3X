# LLM reasons v2 — delivery addendum (2026-12-30, before any answer)

The sealed preregistration (`llm_reasons_v2.py`, SHA-256 in `llm_reasons_v2_SEAL.txt`)
says each answering session sees only its 56 prompts and uses no tools. The prompts are
too long to paste into one message, so the delivery is:

- Each condition goes to one fresh assistant session. It reads its own prompt file
  (`prompts_BLIND.txt` or `prompts_LINES.txt`, built from `prompts.json` of this folder)
  with one file read, answers every prompt from its own knowledge, and writes one answer
  file (`answers_BLIND.json` / `answers_LINES.json`). It is told not to open any other
  file, not to run code, not to use an engine, search or the web.
- The two sessions do not see each other's prompts or answers, the engine reports, v1's
  results or this repository.
- Nothing else changes: prompt text, sample, grading, endpoints and gates are as sealed.
