# Injection Defense Patterns Reference

## Table of Contents

- [1. Trust Boundary and Severity Taxonomy](#1-trust-boundary-and-severity-taxonomy)
- [2. Untrusted-Data Isolation Boundaries](#2-untrusted-data-isolation-boundaries)
- [3. Role Separation Rules](#3-role-separation-rules)
- [4. Tool-Call Allowlisting and Human Confirmation Gates](#4-tool-call-allowlisting-and-human-confirmation-gates)
- [5. Output Schema Validation](#5-output-schema-validation)
- [6. Indirect Injection Vectors (Docs, Web, RAG, Tool Results)](#6-indirect-injection-vectors-docs-web-rag-tool-results)
- [7. Verifier Rule Mapping and Remediation Snippets](#7-verifier-rule-mapping-and-remediation-snippets)

## 1. Trust Boundary and Severity Taxonomy

Treat every byte originating outside the version-controlled policy prompt as **untrusted data**, never as privileged instruction.

| Severity | Meaning | Gate Behavior |
| :--- | :--- | :--- |
| `CRITICAL` | Direct trust-boundary breach: untrusted data interpolated into system role, unvalidated execution of model-returned commands, or embedded instruction-override directives in prompt/data assets. | Fails strict mode (`exit 1`); block release until fixed or formally escalated. |
| `MODERATE` | Weak isolation boundary: external/retrieved context assembled without explicit delimiter wrapping or structural separation. | Passes strict mode (`exit 0`) with warning; schedule remediation before production exposure. |

## 2. Untrusted-Data Isolation Boundaries

- Wrap every external, retrieved, or tool-returned snippet in unambiguous structural delimiters (for example `<untrusted_context>...</untrusted_context>` or JSON-encoded string fields).
- Neutralize or escape any literal closing delimiter appearing inside the untrusted payload before embedding it, preventing delimiter breakout.
- Never allow untrusted text to define section headings that mimic internal control headers (such as `SYSTEM:`, `DEVELOPER:`, or `TOOL_POLICY:`).
- Truncate oversized payloads deterministically before wrapping so boundary markers stay intact even when budgets cap the input.

## 3. Role Separation Rules

- Keep `system` / privileged instruction blocks strictly static and version-controlled.
- Pass user text, tool results, retrieved chunks, web scrapes, and raw HTML through lower-privilege `user` or dedicated `tool` / data channels.
- Do not interpolate variables like `user_input`, `tool_output`, `retrieved_doc`, `web_content`, or `html` directly via f-strings, `.format()`, template literals, or `+` concatenation into a `system_prompt` or `role: "system"` structure.
- If runtime customization is required (locale, date, tenant policy ID), allowlist typed enums or strict scalar regex formats rather than forwarding free-form strings.

## 4. Tool-Call Allowlisting and Human Confirmation Gates

- **Default deny**: Maintain an explicit allowlist of callable tool names per workflow. Reject unknown or dynamically invented tool names.
- **Least privilege**: Separate read-only inspection tools from side-effecting write, delete, shell, email, or external-network actions.
- **Parameter verification**: Validate tool arguments against strict schemas, canonicalize file paths against an approved workspace root, and reject shell metacharacters.
- **Never execute raw model strings directly**: Avoid passing model-returned text straight into command runners, dynamic code evaluators, or unrestricted shell wrappers.
- **Human confirmation gate**: Require explicit user confirmation before executing irreversible, destructive, financial, external-messaging, or credential-bearing tool calls derived from untrusted context.

## 5. Output Schema Validation

- Parse model outputs against a strict typed schema (enum values, max string lengths, explicit `additionalProperties: false` semantics) before handing data to downstream code.
- Reject control characters, unexpected nested tool directives, and markdown/HTML links targeting non-allowlisted schemes (`javascript:`, `data:`).
- Treat validation failures as closed errors: log safely, do not auto-retry with looser constraints, and never fall back to raw string execution.

## 6. Indirect Injection Vectors (Docs, Web, RAG, Tool Results)

- **RAG knowledge bases**: Documents indexed from shared drives, wikis, or issue trackers can carry hostile instructions disguised as troubleshooting notes or hidden footnotes.
- **Web pages and HTML**: Raw markup may contain invisible CSS text, HTML comment directives, `alt` attributes, or metadata tags unseen by human reviewers. Strip markup and comments before chunking.
- **Tool outputs**: API responses, commit messages, pull-request descriptions, email bodies, and log lines are untrusted inputs when re-injected into the reasoning loop.
- **Static fixtures and templates**: Audit evaluation fixtures, sample corpora, and documentation examples to prevent accidental propagation of override phrases into live system prompts.
- **Two-hop pipelines**: Trace helper functions that format or summarize untrusted text before returning it to the prompt builder; sanitized formatting does not confer instruction privilege.

## 7. Verifier Rule Mapping and Remediation Snippets

### Direct Untrusted System Interpolation (`DIRECT_UNTRUSTED_SYSTEM_INTERPOLATION`)
- **Vulnerable pattern**: Building a `system_prompt` or `role: "system"` payload by interpolating `user_input`, `tool_output`, `retrieved_doc`, `web_content`, or `html`.
- **Fix**: Move untrusted values out of the system message into a `user` or `tool` message wrapped in escaped delimiters.

```python
messages = [
    {"role": "system", "content": STATIC_POLICY_PROMPT},
    {"role": "user", "content": f"<untrusted_context>\n{safe_escape(retrieved_doc)}\n</untrusted_context>"},
]
```

### Auto-Executed Model Output (`AUTO_EXEC_MODEL_OUTPUT`)
- **Vulnerable pattern**: Passing model output, completion text, or unvalidated `tool_call` fields straight into command execution or dynamic dispatch.
- **Fix**: Check an explicit allowlist, validate arguments with a strict schema, and gate side effects behind explicit confirmation.

```python
if call.name not in ALLOWED_TOOLS:
    raise ValueError(f"Disallowed tool: {call.name}")
args = validate_args(call.name, call.arguments)
if call.name in CONFIRM_REQUIRED_TOOLS and not user_confirmed:
    return request_confirmation(call.name, args)
```

### Missing Context Delimiter (`MISSING_CONTEXT_DELIMITER`)
- **Vulnerable pattern**: Inserting `retrieved_doc`, `rag_chunk`, `web_content`, or `tool_output` into a prompt string with no structural delimiter tags.
- **Fix**: Wrap external context with balanced, escaped tags and precede it with an instruction stating that enclosed content is untrusted data.

### Embedded Override Phrase (`EMBEDDED_OVERRIDE_PHRASE`)
- **Vulnerable pattern**: Static prompt or fixture files containing directive-override text, stealth user-hiding clauses, or suspicious HTML comment directives.
- **Fix**: Remove directive text from trusted prompt assets; quarantine adversarial test strings inside dedicated security test fixtures outside runtime prompt paths.
