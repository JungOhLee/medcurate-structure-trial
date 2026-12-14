"""LLM-as-a-judge for M1: map agent variable names to gold variables through an OpenAI-compatible
Chat Completions endpoint (vLLM, or any compatible server).

The judge sees only the research question, the gold variable list (key and gold column label) and the agent's
variables (names and the agent's own description of each: definition, source, method, values), never patient
data. The agent's names and descriptions are model output written after reading private data, so by default the
judge may only call a loopback address; pass allow_external=True for anything else.
Every request and response is saved next to the mapping for audit. Standard library only.
"""

from __future__ import annotations

import ipaddress
import json
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from medcurate.config import GoldVariable
from medcurate.contract import SPEC_FIELDS, AgentVariable

SPEC_CHARS = 400  # per description field in the judge prompt

SYSTEM_PROMPT = """You are a clinical data manager checking a data-curation agent's work.
A researcher asked for a dataset for the study described below. The agent extracted variables with names it chose
and described each one: its definition, the raw source, the derivation method and the values it takes.
Map each agent variable to the reference variable(s) that carry the same information.

Rules:
- Judge what the variable contains according to the agent's description, not its name alone. If the name and the
  description disagree, follow the description. A variable without a description is judged by its name.
- Match on meaning, not wording. Different units, codings (e.g. yes/no vs 1/0), languages, abbreviations or a
  reasonable choice of time window still match (e.g. "preop_ca199" matches CA 19-9).
- A variable that records a different attribute of the same thing does not match: the date of an event does not
  match whether the event happened, and an exam's name does not match its date.
- One agent variable may map to several reference variables only if it explicitly combines them (e.g. a single
  "pTNM" column carries T, N and M stage).
- If nothing matches, return an empty list.
- Use only the reference keys listed. Copy each agent variable name exactly.

Answer with JSON only, in this shape:
{"mappings": [{"agent_variable": "<exact name>", "gold_keys": ["<key>", ...], "rationale": "<a few words>"}]}"""


@dataclass
class JudgeConfig:
    base_url: str                  # e.g. http://127.0.0.1:8000/v1
    model: str
    api_key: str | None = None
    temperature: float = 0.0
    max_tokens: int = 32768   # the reasoning comes out of this too; 8192 cut replies short
    batch_size: int = 40
    timeout_s: int = 600
    extra_body: dict = field(default_factory=dict)  # e.g. {"chat_template_kwargs": {"enable_thinking": False}}
    allow_external: bool = False


def check_endpoint(base_url: str, allow_external: bool) -> None:
    host = urllib.parse.urlparse(base_url).hostname or ""
    try:
        loopback = host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = False
    if not loopback and not allow_external:
        raise SystemExit(f"judge endpoint {base_url} is not a loopback address; agent variable names are derived "
                         "from private data, so pass --allow-external-judge only if sending them there is allowed")


def _one_line(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= SPEC_CHARS else text[:SPEC_CHARS - 1] + "…"


def describe(v: AgentVariable) -> str:
    """'- name' then the agent's description fields, indented: SPEC_FIELDS first, then any others it wrote."""
    keys = [f for f in SPEC_FIELDS if v.spec.get(f)] + [k for k in v.spec if k not in SPEC_FIELDS]
    lines = [f"    {k}: {_one_line(v.spec[k])}" for k in keys] or ["    (no description given)"]
    return "\n".join([f"- {v.name}", *lines])


def build_user_message(question: str, gold: list[GoldVariable], variables: list[AgentVariable]) -> str:
    ref = "\n".join(f"- {v.key}: {v.column}" for v in gold)
    agent = "\n".join(describe(v) for v in variables)
    return (f"## Study\n\n{question.strip()}\n\n## Reference variables (key: label)\n\n{ref}\n\n"
            f"## Agent variables (name, then the agent's description)\n\n{agent}\n")


def chat(cfg: JudgeConfig, messages: list[dict]) -> dict:
    body = {"model": cfg.model, "messages": messages, "temperature": cfg.temperature,
            "max_tokens": cfg.max_tokens, **cfg.extra_body}
    headers = {"content-type": "application/json"}
    if cfg.api_key:
        headers["authorization"] = f"Bearer {cfg.api_key}"
    req = urllib.request.Request(cfg.base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers=headers)
    with urllib.request.urlopen(req, timeout=cfg.timeout_s) as r:
        return json.load(r)


def extract_json(text: str) -> dict | None:
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    candidates = [fenced.group(1)] if fenced else []
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start:end + 1])
    for c in candidates:
        try:
            obj = json.loads(c)
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def parse_reply(text: str, names: list[str], valid: set[str]) -> tuple[dict[str, tuple[frozenset[str], str]], list[str]]:
    """({agent variable: (gold keys, rationale)}, problems). Names the reply skipped are left out."""
    obj = extract_json(text)
    if obj is None or not isinstance(obj.get("mappings"), list):
        return {}, ["reply is not the expected JSON object"]
    wanted = set(names)
    out, problems = {}, []
    for m in obj["mappings"]:
        if not isinstance(m, dict):
            continue
        name = m.get("agent_variable")
        if name not in wanted:
            problems.append(f"unknown agent variable {name!r}")
            continue
        keys = m.get("gold_keys") or []
        keys = [keys] if isinstance(keys, str) else keys
        good = frozenset(k for k in keys if isinstance(k, str) and k in valid)
        bad = [k for k in keys if k not in good]
        if bad:
            problems.append(f"{name!r}: dropped unknown gold key(s) {bad}")
        out[name] = (good, str(m.get("rationale") or "")[:300])
    return out, problems


def judge_names(cfg: JudgeConfig, question: str, gold: list[GoldVariable], variables: list[AgentVariable | str],
                log: list[dict]) -> dict[str, tuple[frozenset[str], str]]:
    """Map variables in batches; ones a reply skips are asked once more in batches a quarter the size (at
    temperature 0 the same batch tends to fail the same way, e.g. a reply that is not valid JSON), then stay
    unjudged. Bare names are judged without a description."""
    valid = {v.key for v in gold}
    result: dict[str, tuple[frozenset[str], str]] = {}
    pending = [v if isinstance(v, AgentVariable) else AgentVariable(v) for v in variables]
    for attempt in range(2):
        size = cfg.batch_size if attempt == 0 else max(1, cfg.batch_size // 4)
        missing = []
        for i in range(0, len(pending), size):
            batch = pending[i:i + size]
            names = [v.name for v in batch]
            messages = [{"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": build_user_message(question, gold, batch)}]
            t0 = time.time()
            try:
                resp = chat(cfg, messages)
                text = (resp.get("choices") or [{}])[0].get("message", {}).get("content") or ""
                err = None
            except OSError as e:
                resp, text, err = None, "", f"{type(e).__name__}: {e}"
            mapped, problems = parse_reply(text, names, valid) if err is None else ({}, [err])
            result.update(mapped)
            missing += [v for v in batch if v.name not in mapped]
            log.append({"attempt": attempt, "batch": names, "messages": messages, "response": resp,
                        "problems": problems, "seconds": round(time.time() - t0, 1)})
        pending = missing
        if not pending:
            break
    return result
