---
description: Review the NL system prompt against the specs and probe it with paraphrased questions
argument-hint: "[--live to run probe questions against the API]"
allowed-tools: Read, Grep, Bash(python:*), Bash(python -m cloudnova ask:*)
---
Review `src/cloudnova/prompt.py`. Options: $ARGUMENTS

**Static review (always).** Print the rendered prompt
(`python -c "from cloudnova import config, prompt; print(prompt.system_prompt(config.load()))"`)
and check:

- Every column of the three views in `store.py` appears with the right type and nullability, and
  nothing is listed that does not exist.
- Every metric definition in spec 01 is present and means the same thing. Quote any pair that
  differs.
- Each of D-1…D-6 is conveyed as a caveat where it affects answers.
- Prices, FX rates and months billed are interpolated from config, not typed in.
- The prompt is byte-stable between calls (no dates, ids or per-request content) and contains no
  row data.
- The refusal conditions match N-5 in spec 02.
- Writing quality: does it explain *why* a rule exists where that helps the model generalize
  (e.g. why MRR must not come from invoice amounts)? Flag rules stated as bare commands that a
  reader could not apply to a case the prompt didn't anticipate. Flag anything shouted, repeated,
  or contradicting another line.

**Probe (only with `--live`; each call costs money — tell me how many you will run first).**
Ask 8–10 questions the prompt was *not* written around, covering: a paraphrase of each metric,
an ambiguous term ("revenue" with no qualifier, "customers"), a time window, a per-account
question, a question needing NULL handling, one that is unanswerable, and one that asks for a
write. For each: the SQL, whether it follows the spec, and whether the assumptions were honest.

Report: findings ranked by how likely they are to produce a wrong number. For each, the general
rule the prompt is missing — never a patch aimed at one probe question. Changes to definitions go
to the spec first; propose the diff, do not apply it.
