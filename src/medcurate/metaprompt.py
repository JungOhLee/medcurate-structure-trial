"""Where each stage's prompt comes from: the workflow's `prompt` key (experiment.workflow_prompt).

  request  every stage gets the researcher's request verbatim (the default workflows)
  llm      a meta-prompt config (configs/metaprompt/*.toml): an LLM writes each stage's prompt from the request and
           the data description the agents get (table and column names, no values). It runs outside the sandbox,
           once per task and workflow (`medcurate metaprompt`); the prompt sets are saved under
           tasks/<task>/metaprompts/<workflow>/set<k>/ and repeat i uses set i mod n, the same in every cell.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import shutil
import time
from pathlib import Path

from medcurate.config import REPO_ROOT, Task
from medcurate.render import fill, read_agent_text, request_text, template_values

TEMPLATE = REPO_ROOT / "configs" / "metaprompt" / "template.md"
ROLES = {
    "stage_a": "Explore the raw data and decide (1) the variables the study needs, each with its definition and how "
               "to derive it, and (2) the eligibility criteria: the index date and the inclusion and exclusion "
               "criteria, each with a rule to decide it from the data. It does not build the patient-level table.",
    "stage_b": "Build the final patient-level table: apply the eligibility criteria written by the earlier step to "
               "choose the patients, and extract the variables it defined for each of them.",
    "curate": "The whole curation in one step: decide the variables and the cohort and build the patient-level table.",
    "full": "The whole curation in one step: decide the variables and the eligibility criteria, and build the "
            "patient-level table.",
    "select": "Decide the variables the study needs and how to derive each from the raw data.",
    "extract": "Build the patient-level table with a given list of variables.",
}
_TOKEN = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


def build_message(task: Task, stages: list, description: str) -> str:
    values = {"steps": "\n".join(f"- {s.id}: {ROLES[s.mode]}" for s in stages),
              "request": request_text(task).strip(), "schema": description.strip(),
              "step_ids": ", ".join(s.id for s in stages), "example": json.dumps({s.id: "..." for s in stages})}
    return _TOKEN.sub(lambda m: values[m.group(1)], TEMPLATE.read_text())


def call(cfg: dict, message: str, client=None) -> tuple[str, dict]:
    """(reply text, response record) from the Anthropic Messages API. No fallback model: the meta-prompter is fixed."""
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    with client.messages.stream(model=cfg["model"], max_tokens=cfg.get("max_tokens", 64000),
                                output_config={"effort": cfg.get("effort", "high")},
                                messages=[{"role": "user", "content": message}]) as stream:
        msg = stream.get_final_message()
    text = "".join(b.text for b in msg.content if b.type == "text")
    usage = msg.usage.to_dict() if hasattr(msg.usage, "to_dict") else dict(msg.usage)
    return text, {"id": msg.id, "model": msg.model, "stop_reason": msg.stop_reason, "usage": usage}


def parse(text: str, stage_ids: list[str]) -> dict[str, str] | None:
    """The JSON object {stage id: prompt} in the reply (the last one that parses and has every stage)."""
    for m in reversed(list(re.finditer(r"\{", text))):
        try:
            obj, _ = json.JSONDecoder().raw_decode(text[m.start():])
        except ValueError:
            continue
        if isinstance(obj, dict) and all(isinstance(obj.get(s), str) and obj[s].strip() for s in stage_ids):
            return {s: obj[s].strip() for s in stage_ids}
    return None


def generate(cfg: dict, message: str, stage_ids: list[str], log_dir: Path, client=None) -> dict[str, str]:
    log_dir.mkdir(parents=True, exist_ok=True)
    for attempt in range(cfg.get("attempts", 3)):
        t0 = time.time()
        text, resp = call(cfg, message, client)
        prompts = parse(text, stage_ids)
        (log_dir / f"attempt{attempt}.json").write_text(json.dumps(
            {"reply": text, "response": resp, "parsed": prompts is not None, "seconds": round(time.time() - t0, 1)},
            indent=1, ensure_ascii=False) + "\n")
        if prompts:
            return prompts
    raise SystemExit(f"meta-prompt: no usable reply after {cfg.get('attempts', 3)} attempts (see {log_dir})")


def saved_dir(task: Task, workflow: str) -> Path:
    return task.dir / "metaprompts" / workflow


def description_text(task: Task) -> str:
    level = task.default_description
    return fill(read_agent_text(task.description_path(level)), template_values(task), f"description {level}").strip()


def write_sets(cfg: dict, task: Task, workflow: str, stages: list, *, client=None, force: bool = False) -> Path:
    """Write cfg['n_prompts'] prompt sets for the task and workflow. They are shared by every experiment, so an
    existing set is replaced only with force."""
    out = saved_dir(task, workflow)
    if out.exists() and not force:
        raise SystemExit(f"{out} exists; every experiment uses these prompts, pass --force to replace them")
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    message = build_message(task, stages, description_text(task))
    stage_ids = [s.id for s in stages]
    try:
        for k in range(int(cfg.get("n_prompts", 3))):
            d = tmp / f"set{k}"
            for sid, text in generate(cfg, message, stage_ids, d / "generation", client).items():
                (d / f"prompt_{sid}.md").write_text(text + "\n")
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    (tmp / "message.md").write_text(message)
    (tmp / "generation.json").write_text(json.dumps(
        {"config": cfg, "task": task.name, "workflow": workflow, "stages": stage_ids,
         "description": task.default_description, "message_sha256": hashlib.sha256(message.encode()).hexdigest(),
         "created": datetime.datetime.now().isoformat(timespec="seconds")}, indent=1, ensure_ascii=False) + "\n")
    shutil.rmtree(out, ignore_errors=True)
    tmp.rename(out)
    return out


def read_sets(task: Task, workflow: str, stage_ids: list[str]) -> list[dict[str, str]]:
    out = saved_dir(task, workflow)
    sets = sorted(out.glob("set*"), key=lambda p: int(p.name[3:]) if p.name[3:].isdigit() else -1)
    if not sets:
        raise SystemExit(f"no saved meta-prompts in {out}; write them once with: medcurate metaprompt --task "
                         f"{task.name} --workflow {workflow} (README, Meta-prompt)")
    result = []
    for d in sets:
        missing = [s for s in stage_ids if not (d / f"prompt_{s}.md").exists()]
        if missing:
            raise SystemExit(f"{d} has no prompt for stage(s) {', '.join(missing)}")
        result.append({s: (d / f"prompt_{s}.md").read_text().strip() for s in stage_ids})
    return result


def stage_prompts(cfg: dict, task: Task, workflow: str, stage_ids: list[str], ep_ids: list[str]
                  ) -> dict[str, dict[str, str]]:
    """{episode: {stage id: prompt}}."""
    kind = cfg.get("kind", "request")
    if kind == "request":
        text = request_text(task)
        return {e: {s: text for s in stage_ids} for e in ep_ids}
    if kind == "llm":
        sets = read_sets(task, workflow, stage_ids)
        return {e: sets[i % len(sets)] for i, e in enumerate(ep_ids)}
    raise SystemExit(f"meta-prompt kind {kind!r} is not implemented")


def write_prompts(run_dir: Path, cfg: dict, prompts: dict[str, dict[str, str]], source: Path | None = None) -> None:
    base = run_dir / "metaprompt"
    for ep, per_stage in prompts.items():
        (base / ep).mkdir(parents=True, exist_ok=True)
        for sid, text in per_stage.items():
            (base / ep / f"prompt_{sid}.md").write_text(text)
    where = (str(source.relative_to(REPO_ROOT)) if source.is_relative_to(REPO_ROOT) else str(source)) if source else None
    (base / "config.json").write_text(json.dumps({**cfg, "source": where}, indent=1, ensure_ascii=False) + "\n")
    if source and (source / "generation.json").exists():
        shutil.copyfile(source / "generation.json", base / "generation.json")


def read_prompts(run_dir: Path, stage_ids: list[str], ep_ids: list[str]) -> dict[str, dict[str, str]] | None:
    """Prompts written by an earlier start of the same run, so that a resumed run keeps them."""
    base = run_dir / "metaprompt"
    files = {e: {s: base / e / f"prompt_{s}.md" for s in stage_ids} for e in ep_ids}
    if not all(p.exists() for per in files.values() for p in per.values()):
        return None
    return {e: {s: p.read_text() for s, p in per.items()} for e, per in files.items()}
