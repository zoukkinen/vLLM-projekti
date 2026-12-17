import runpy
import sys
from types import SimpleNamespace


def load_plugin(monkeypatch):
    class BaseParser:
        def extract_tool_calls_streaming(self, *args):
            return args[1]

    manager = SimpleNamespace(register_module=lambda name: lambda parser: parser)
    monkeypatch.setitem(sys.modules, "vllm.tool_parsers", SimpleNamespace(ToolParserManager=manager))
    monkeypatch.setitem(sys.modules, "vllm.tool_parsers.hermes_tool_parser",
                        SimpleNamespace(Hermes2ProToolParser=BaseParser))
    return runpy.run_path("src/launcher/qwen_tool_parser.py")


def test_alternate_tags_are_normalized_without_changing_json_arguments(monkeypatch):
    normalize = load_plugin(monkeypatch)["normalize_tags"]
    text = '<tool-call>\n{"name":"test","arguments":{"example":"<tool-call> literal </tool-call>"}}\n</tool-call>'
    expected = '<tool_call>\n{"name":"test","arguments":{"example":"<tool-call> literal </tool-call>"}}\n</tool_call>'
    assert normalize(text) == expected
    assert normalize(expected) == expected


def test_streaming_normalizes_partial_markers_before_the_parser_can_emit_them(monkeypatch):
    parser = load_plugin(monkeypatch)["QwenHermesToolParser"]()
    for prefix in ("<tool-", "<tool-c", "<tool-cal", "<tool-call", "</tool-"):
        assert parser.extract_tool_calls_streaming("", prefix, "", [], [], [], None) == prefix.replace("-", "_")
    incomplete_json = '<tool-call>{"arguments":{"example":"<tool-cal'
    assert parser.extract_tool_calls_streaming("", incomplete_json, "", [], [], [], None) == (
        '<tool_call>{"arguments":{"example":"<tool-cal'
    )
