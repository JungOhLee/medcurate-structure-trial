import json

from medcurate.responses_bridge import Bridge, Completion, responses_to_chat

FN = {"type": "function", "name": "exec_command", "parameters": {"type": "object", "properties": {}}}


def test_subagent_tools_are_flattened_and_get_their_namespace_back():
    group = {"type": "namespace", "name": "multi_agent_v1",
             "tools": [{"type": "function", "name": "spawn_agent"}, {"type": "function", "name": "wait_agent"}]}
    messages, tools, extra = responses_to_chat({"tools": [FN, group], "input": "hi"})
    assert [t["function"]["name"] for t in tools] == ["exec_command", "spawn_agent", "wait_agent"]
    assert extra["namespaces"] == {"spawn_agent": "multi_agent_v1", "wait_agent": "multi_agent_v1"}
    c = Completion()
    c.calls = {0: {"id": "c1", "name": "spawn_agent", "arguments": "{}"}, 1: {"id": "c2", "name": "exec_command",
                                                                            "arguments": "{}"}}
    spawn, shell = c.output_items(extra["namespaces"], extra["custom"])
    assert spawn["namespace"] == "multi_agent_v1" and "namespace" not in shell


def test_a_subagents_custom_exec_tool_round_trips():
    """A subagent's tools come as an additional_tools input item; its `exec` tool takes free text (JavaScript)."""
    item = {"type": "additional_tools", "role": "developer", "tools": [
        {"type": "namespace", "name": "functions", "tools": [{"type": "custom", "name": "exec", "description": "JS"},
                                                             {"type": "function", "name": "wait"}]},
        {"type": "web_search"}]}
    body = {"tools": [], "input": [item, {"type": "message", "role": "user", "content": "go"},
                                   {"type": "custom_tool_call", "call_id": "c1", "name": "exec", "input": "text(1)"},
                                   {"type": "custom_tool_call_output", "call_id": "c1", "output": "1"}]}
    messages, tools, extra = responses_to_chat(body)
    assert [t["function"]["name"] for t in tools] == ["exec", "wait"] and extra["custom"] == {"exec"}
    assert tools[0]["function"]["parameters"]["required"] == ["input"] and extra["dropped_tools"] == ["web_search:None"]
    assert not any("additional_tools" in json.dumps(m) for m in messages)        # tools, not text
    call = messages[-2]["tool_calls"][0]
    assert call["function"] == {"name": "exec", "arguments": json.dumps({"input": "text(1)"})}
    assert messages[-1] == {"role": "tool", "tool_call_id": "c1", "content": "1"}
    c = Completion()
    c.calls = {0: {"id": "c2", "name": "exec", "arguments": json.dumps({"input": "text(2)"})}}
    (out,) = c.output_items(extra["namespaces"], extra["custom"])
    assert (out["type"], out["input"], out["namespace"]) == ("custom_tool_call", "text(2)", "functions")


def test_every_request_goes_to_the_served_model_at_the_configured_effort(tmp_path):
    body = {"model": "gpt-6.1-sol", "reasoning": {"effort": "low"}, "input": "hi"}
    messages, tools, extra = responses_to_chat(body)
    plain = Bridge(("h", 1), tmp_path / "proxy.log", 16384, {}, "qwen38", None)
    req = plain.chat_request(body, messages, tools, extra)
    assert req["model"] == "qwen38" and "chat_template_kwargs" not in req
    set_ = Bridge(("h", 1), tmp_path / "proxy.log", 16384, {}, "qwen38", "medium")
    assert set_.chat_request(body, messages, tools, extra)["chat_template_kwargs"] == {"reasoning_effort": "medium"}
