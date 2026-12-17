"""vLLM plugin for Qwen2 models that emit both Hermes tag spellings."""

import re

from vllm.tool_parsers import ToolParserManager
from vllm.tool_parsers.hermes_tool_parser import Hermes2ProToolParser


# A JSON string, including an unfinished streaming string, takes precedence over
# tags. Tool arguments can contain literal tags, for example when editing code.
TAGS = re.compile(r'"(?:\\[\s\S]|[^"\\])*(?:"|\\?$)|</?tool-call>')
STREAM_TAGS = re.compile(TAGS.pattern + r'|</?tool-(?:c(?:a(?:l(?:l)?)?)?)?$')


def normalize_tags(text, streaming=False):
    pattern = STREAM_TAGS if streaming else TAGS
    return pattern.sub(lambda match: match[0].replace("-", "_") if match[0].startswith("<") else match[0], text)


@ToolParserManager.register_module("gpu_studio_qwen_hermes")
class QwenHermesToolParser(Hermes2ProToolParser):
    def extract_tool_calls(self, model_output, request):
        normalized = normalize_tags(model_output)
        result = super().extract_tool_calls(normalized, request)
        if not result.tools_called and normalized != model_output:
            return super().extract_tool_calls(model_output, request)
        return result

    def extract_tool_calls_streaming(self, previous_text, current_text, delta_text,
                                     previous_token_ids, current_token_ids, delta_token_ids, request):
        # The Hermes parser re-parses current_text and tracks emitted offsets.
        # The spelling change preserves character offsets, even for partial tags.
        return super().extract_tool_calls_streaming(
            previous_text, normalize_tags(current_text, streaming=True), delta_text,
            previous_token_ids, current_token_ids, delta_token_ids, request,
        )
