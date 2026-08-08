# AstrBot Prompt Injection

This plugin appends configurable prompt context when AstrBot is about to call an LLM for a private or group message.

## Configuration

- `enabled`: global switch.
- `prompt`: text to inject. Supports `{message}`, `{user_name}`, `{session_id}`, `{group_id}`, and `{chat_type}`.
- `scope`: `all`, `private`, or `group`.
- `keywords`: optional keyword list. Empty means every message.
- `keyword_match`: `contains` matches any keyword; `all` requires every keyword.
- `temporary`: keep the injected context out of conversation history when AstrBot supports temporary text parts.

The plugin uses the `on_llm_request` hook and `extra_user_content_parts`, so it does not modify the system prompt.
