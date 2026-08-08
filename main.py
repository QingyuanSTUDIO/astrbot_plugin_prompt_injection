"""Inject configurable prompt context into every LLM request."""

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.provider import ProviderRequest
from astrbot.api.star import Context, Star, register
from astrbot.core.agent.message import TextPart
from astrbot.core.config import AstrBotConfig


@register(
    "astrbot_plugin_prompt_injection",
    "AstrBot",
    "Inject configurable prompt context into private and group chats.",
    "1.0.0",
)
class PromptInjectionPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.enabled = bool(config.get("enabled", True))
        self.prompt = str(config.get("prompt", "") or "").strip()
        self.scope = str(config.get("scope", "all") or "all").lower()
        self.keywords = [
            str(item).strip()
            for item in (config.get("keywords", []) or [])
            if str(item).strip()
        ]
        self.keyword_match = str(config.get("keyword_match", "contains") or "contains")
        self.temporary = bool(config.get("temporary", True))
        self._injected_events: set[int] = set()

    def _scope_matches(self, event: AstrMessageEvent) -> bool:
        message_obj = getattr(event, "message_obj", None)
        group_id = str(getattr(message_obj, "group_id", "") or "")
        if self.scope == "group":
            return bool(group_id)
        if self.scope == "private":
            return not bool(group_id)
        return True

    def _keyword_matches(self, event: AstrMessageEvent) -> bool:
        if not self.keywords:
            return True
        message = str(getattr(event, "message_str", "") or "")
        if self.keyword_match == "all":
            return all(keyword in message for keyword in self.keywords)
        return any(keyword in message for keyword in self.keywords)

    def _render_prompt(self, event: AstrMessageEvent) -> str:
        message_obj = getattr(event, "message_obj", None)
        group_id = str(getattr(message_obj, "group_id", "") or "")
        values = {
            "message": str(getattr(event, "message_str", "") or ""),
            "user_name": str(event.get_sender_name() or ""),
            "session_id": str(getattr(event, "unified_msg_origin", "") or ""),
            "group_id": group_id,
            "chat_type": "group" if group_id else "private",
        }
        try:
            return self.prompt.format(**values).strip()
        except (KeyError, ValueError):
            logger.warning("Prompt template has an unknown placeholder; injecting unchanged")
            return self.prompt

    @filter.on_llm_request()
    async def inject_prompt(self, event: AstrMessageEvent, req: ProviderRequest):
        if not self.enabled or not self.prompt:
            return
        if not self._scope_matches(event) or not self._keyword_matches(event):
            return
        event_key = id(event)
        if event_key in self._injected_events:
            return
        self._injected_events.add(event_key)
        if len(self._injected_events) > 2048:
            self._injected_events.clear()
        rendered = self._render_prompt(event)
        if not rendered:
            return
        part = TextPart(text=f"<prompt_injection>\n{rendered}\n</prompt_injection>")
        if self.temporary and hasattr(part, "mark_as_temp"):
            part = part.mark_as_temp()
        req.extra_user_content_parts.append(part)

    async def terminate(self):
        self._injected_events.clear()
