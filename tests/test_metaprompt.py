import json
from types import SimpleNamespace

import pytest

from medcurate import metaprompt
from medcurate.experiment import Stage, load_config

STAGES = [Stage("A", "stage_a", {}), Stage("B", "stage_b", {"variables": "A", "criteria": "A"})]
CFG = {"name": "t", "kind": "llm", "model": "claude-opus-5-5", "effort": "high", "n_prompts": 2, "attempts": 2}


class Stream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.msg


class FakeClient:
    """Stands in for anthropic.Anthropic(): the first reply is not JSON, later ones are."""

    def __init__(self):
        self.requests = []
        self.messages = self

    def stream(self, **req):
        self.requests.append(req)
        n = len(self.requests)
        text = "thinking aloud" if n == 1 else f'Here: {{"A": "prompt A{n}", "B": "prompt B{n}"}}'
        return Stream(SimpleNamespace(id=f"msg{n}", model=req["model"], stop_reason="end_turn",
                                      usage={"input_tokens": 10, "output_tokens": 5},
                                      content=[SimpleNamespace(type="thinking", thinking=""),
                                               SimpleNamespace(type="text", text=text)]))


@pytest.fixture
def client():
    return FakeClient()


@pytest.fixture
def saved(tmp_path, monkeypatch):
    monkeypatch.setattr(metaprompt, "saved_dir", lambda task, wf: tmp_path / "metaprompts" / wf)
    return tmp_path / "metaprompts"


def test_sets_written_once_and_shared_by_repeats(client, saved, synth_task):
    out = metaprompt.write_sets(CFG, synth_task, "ab_opus55", STAGES, client=client)
    assert (out / "set0" / "prompt_A.md").read_text() == "prompt A2\n"            # set 0 needed a second attempt
    assert (out / "set1" / "prompt_B.md").read_text() == "prompt B3\n"
    assert len(list(out.rglob("attempt*.json"))) == 3
    gen = json.loads((out / "generation.json").read_text())
    assert gen["config"]["model"] == "claude-opus-5-5" and gen["stages"] == ["A", "B"]
    req = client.requests[0]
    assert req["model"] == "claude-opus-5-5" and req["output_config"] == {"effort": "high"}
    assert "temperature" not in req
    message = req["messages"][0]["content"]
    assert "- A: Explore the raw data" in message and metaprompt.description_text(synth_task) in message
    prompts = metaprompt.stage_prompts(CFG, synth_task, "ab_opus55", ["A", "B"], ["rep00", "rep01", "rep02"])
    assert prompts["rep00"] == {"A": "prompt A2", "B": "prompt B2"} and prompts["rep02"] == prompts["rep00"]
    assert prompts["rep01"] == {"A": "prompt A3", "B": "prompt B3"}
    with pytest.raises(SystemExit, match="--force"):
        metaprompt.write_sets(CFG, synth_task, "ab_opus55", STAGES, client=client)


def test_missing_sets_say_how_to_write_them(saved, synth_task):
    with pytest.raises(SystemExit, match="medcurate metaprompt --task"):
        metaprompt.stage_prompts(CFG, synth_task, "ab_opus55", ["A", "B"], ["rep00"])


def test_request_gives_the_request_to_every_stage(synth_task):
    prompts = metaprompt.stage_prompts({"kind": "request"}, synth_task, "ab", ["A", "B"], ["rep00"])
    assert prompts["rep00"]["A"] == prompts["rep00"]["B"] and prompts["rep00"]["A"].strip()


def test_opus_config():
    from medcurate.experiment import workflow_prompt
    cfg = load_config("metaprompt", "opus55")
    assert (cfg["kind"], cfg["model"], cfg["n_prompts"]) == ("llm", "claude-opus-5-5", 3)
    assert workflow_prompt(load_config("workflow", "ab_opus55"))["name"] == "opus55"
    assert workflow_prompt(load_config("workflow", "single"))["kind"] == "request"


def test_parse_takes_the_object_with_every_stage():
    text = 'draft {"A": "x"} final {"A": "a", "B": "b"} trailing'
    assert metaprompt.parse(text, ["A", "B"]) == {"A": "a", "B": "b"}
    assert metaprompt.parse('{"A": "a"}', ["A", "B"]) is None
