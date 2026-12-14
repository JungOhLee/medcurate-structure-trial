#!/usr/bin/env python3
"""ws: the team tool for this repository and the workstation around it. Standard library only.

Works in any clone (laptop or workstation):
  ws render                      regenerate the generated blocks (README map, component pages, experiments index)
  ws check [--range A..B]        check commits against the team rules (data, ownership, versions)
  ws phi-check [PATH ...]        scan files for data-like content, with the same rules as the hooks
  ws new-exp SLUG --kind run|rescore|audit [--owner ID] [--from TOML]
  ws variant new COMPONENT SLUG --base VERSION [--author ID] [--paths P ...] [--entry CMD] [--reason TEXT]
  ws variant list
  ws hook pre-push               client hook: data scan, and laptops push only lap/<id>/* or land/<id>/*

Workstation only (needs ws.toml in the workstation root):
  ws status [--out FILE]         write STATUS.md from the hub repo and the workstation folders
  ws sync                        relay with GitHub: import lap/* and land/*, land, mirror out, publish status
  ws hook pre-receive|post-receive   hub hooks
  ws install                     copy this tool and the hooks into the workstation (PI)
  ws import-legacy-runs DIR --map OLD=CARD ...   manifests for run folders made before manifests existed

Rules are described in AGENTS.md and CONTRIBUTING.md. Messages are Korean; rule ids are English.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ZERO = "0" * 40
DATA_EXT = {".csv", ".tsv", ".xlsx", ".xls", ".parquet", ".feather", ".pkl", ".pickle", ".npy", ".npz", ".h5",
            ".hdf5", ".sqlite", ".db", ".jsonl", ".sav", ".dta", ".sas7bdat"}
MAX_BYTES = 1_000_000
PATTERNS = {  # name -> regex; matched text is never printed
    "approval-number": re.compile(r"\b\d{4}-\d{3}-\d{4}\b"),
    "resident-number": re.compile(r"\b\d{6}-[1-4]\d{6}\b"),
}
STALE_DAYS = 14
BOT = "ws-sync"
COMPONENT_KEYS = ("skeleton", "workflow", "evaluation")


# ---------------------------------------------------------------- small helpers

def run(args, cwd=None, check=True, input=None, env=None):
    p = subprocess.run(args, cwd=cwd, text=True, capture_output=True, input=input, env=env)
    if check and p.returncode != 0:
        raise SystemExit(f"command failed: {' '.join(map(str, args))}\n{p.stderr.strip()}")
    return p


def git(repo, *args, check=True, input=None, env=None) -> str:
    return run(["git", "-C", str(repo), *args], check=check, input=input, env=env).stdout


def today() -> str:
    return dt.date.today().isoformat()


def now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def glob_re(pattern: str) -> re.Pattern:
    if pattern.endswith("/"):
        pattern += "**"
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"; i += 3
        elif pattern.startswith("**", i):
            out += ".*"; i += 2
        elif pattern[i] == "*":
            out += "[^/]*"; i += 1
        elif pattern[i] == "?":
            out += "[^/]"; i += 1
        else:
            out += re.escape(pattern[i]); i += 1
    return re.compile(out + r"\Z")


def matches(path: str, pattern: str) -> bool:
    return bool(glob_re(pattern).match(path))


# ---------------------------------------------------------------- front matter (a YAML subset)

def _scalar(s: str):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    if s in ("true", "false"):
        return s == "true"
    if s in ("null", "~", ""):
        return None
    return s


def _split_flow(s: str) -> list[str]:
    parts, depth, cur, quote = [], 0, "", None
    for ch in s:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur); cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return [p.strip() for p in parts]


def _value(s: str):
    s = s.strip()
    if s.startswith("[") and s.endswith("]"):
        return [_value(p) for p in _split_flow(s[1:-1])]
    if s.startswith("{") and s.endswith("}"):
        d = {}
        for p in _split_flow(s[1:-1]):
            k, _, v = p.partition(":")
            d[_scalar(k)] = _value(v)
        return d
    return _scalar(s)


def front_matter(text: str | None) -> tuple[dict, str]:
    if not text or not text.startswith("---\n"):
        return {}, text or ""
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}, text
    head, body = text[4:end], text[end + 5:]
    data, key = {}, None
    for line in head.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t")) and key is not None:
            item = line.strip()
            if item.startswith("- "):
                if not isinstance(data.get(key), list):
                    data[key] = []
                data[key].append(_value(item[2:]))
            else:
                k, _, v = item.partition(":")
                if not isinstance(data.get(key), dict):
                    data[key] = {}
                data[key][_scalar(k)] = _value(v)
            continue
        k, _, v = line.partition(":")
        key = k.strip()
        data[key] = _value(v) if v.strip() else None
    return data, body


def section(body: str, title: str) -> list[str]:
    """Lines of the '## title' section (bullets only)."""
    out, on = [], False
    for line in body.splitlines():
        if line.startswith("## "):
            on = line[3:].strip().startswith(title)
            continue
        if on and line.strip().startswith("- "):
            out.append(line.strip()[2:])
    return out


# ---------------------------------------------------------------- reading a tree (a git ref or a folder)

class Tree:
    def __init__(self, repo=None, ref=None, root=None):
        self.repo, self.ref, self.root = repo, ref, Path(root) if root else None
        self._files = None

    def files(self) -> list[str]:
        if self._files is None:
            if self.root:
                tracked = git(self.root, "ls-files", "--cached", "--others", "--exclude-standard").splitlines()
                self._files = sorted(f for f in tracked if (self.root / f).exists())
            else:
                self._files = git(self.repo, "ls-tree", "-r", "--name-only", self.ref).splitlines()
        return self._files

    def read(self, path: str) -> str | None:
        if self.root:
            p = self.root / path
            return p.read_text() if p.is_file() else None
        p = run(["git", "-C", str(self.repo), "show", f"{self.ref}:{path}"], check=False)
        return p.stdout if p.returncode == 0 else None


class Model:
    """Everything the rules need, read from one tree."""

    def __init__(self, tree: Tree):
        self.tree = tree
        roster = tomllib.loads(tree.read("roster.toml") or "")
        self.people = roster.get("people", {})
        self.project = roster.get("project", {})
        self.pi = self.project.get("pi")
        self.pi_paths = self.project.get("pi_paths", [])
        self.components = {}
        for f in tree.files():
            m = re.fullmatch(r"components/([^/_][^/]*)/README\.md", f)
            if m:
                fm, body = front_matter(tree.read(f))
                fm.setdefault("id", m.group(1))
                fm["_body"] = body
                vt = tomllib.loads(tree.read(f"components/{m.group(1)}/variants.toml") or "")
                fm["_variants"] = vt.get("variant", [])
                self.components[fm["id"]] = fm
        self.cards = {}
        for f in tree.files():
            m = re.fullmatch(r"experiments/([^/]+)/README\.md", f)
            if m:
                fm, body = front_matter(tree.read(f))
                fm.setdefault("id", m.group(1))
                fm["_body"] = body
                self.cards[fm["id"]] = fm
        self.epochs = tomllib.loads(tree.read("epochs.toml") or "").get("epoch", [])
        allow = tree.read(".phi-allow") or ""
        self.allow = [l.split("#")[0].strip() for l in allow.splitlines() if l.split("#")[0].strip()]

    def person_of_author(self, name: str) -> str | None:
        if name == BOT:
            return BOT
        for pid, p in self.people.items():
            if name == pid or name in p.get("git_names", []):
                return pid
        return None

    def name(self, pid: str | None) -> str:
        if pid in self.people:
            return self.people[pid].get("name", pid)
        return pid or "?"

    def variants(self):
        for cid, c in self.components.items():
            for v in c["_variants"]:
                yield cid, v

    def owner_of(self, path: str):
        """(kind, id, owner) of a path, or None if nobody owns it."""
        for cid, v in self.variants():
            if any(matches(path, p) for p in v.get("paths", [])):
                return ("variant", v["id"], v.get("author"))
        m = re.match(r"experiments/([^/]+)/", path)
        if m and m.group(1) in self.cards:
            return ("experiment", m.group(1), self.cards[m.group(1)].get("owner"))
        m = re.match(r"components/([^/]+)/proposals/", path)
        if m:
            return ("proposal", m.group(1), None)  # drafts: anyone may add one
        best = None
        for cid, c in self.components.items():
            pats = list(c.get("paths") or []) + [f"components/{cid}/"]
            for p in pats:
                if matches(path, p) and (best is None or len(p) > best[0]):
                    best = (len(p), ("component", cid, c.get("owner")))
        if best:
            return best[1]
        if any(matches(path, p) for p in self.pi_paths):
            return ("project", "pi", self.pi)
        return None

    def allowed_data(self, path: str) -> bool:
        return any(matches(path, p) for p in self.allow)


# ---------------------------------------------------------------- checks

class Finding:
    def __init__(self, level, rule, message, count=1):
        self.level, self.rule, self.message, self.count = level, rule, message, count

    def __str__(self):
        return f"[{self.level}] {self.rule}: {self.message}"


def commits_in(repo, old, new) -> list[str]:
    if new == ZERO:
        return []
    if old == ZERO:
        out = git(repo, "rev-list", new, "--not", "--all")
    else:
        out = git(repo, "rev-list", f"{old}..{new}")
    return out.split()


def changed(repo, commit) -> list[tuple[str, str]]:
    out = git(repo, "diff-tree", "-r", "--no-commit-id", "--root", "--name-status", "-m", "--first-parent", commit)
    res = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            res.append((parts[0][0], parts[-1]))
    return res


def data_findings(repo, commits, model: Model) -> list[Finding]:
    counts: dict[str, int] = {}
    for c in commits:
        for status, path in changed(repo, c):
            if status == "D" or model.allowed_data(path):
                continue
            if Path(path).suffix.lower() in DATA_EXT:
                counts["data-file"] = counts.get("data-file", 0) + 1
            size = run(["git", "-C", str(repo), "cat-file", "-s", f"{c}:{path}"], check=False).stdout.strip()
            if size.isdigit() and int(size) > MAX_BYTES:
                counts["large-file"] = counts.get("large-file", 0) + 1
                continue
            blob = run(["git", "-C", str(repo), "show", f"{c}:{path}"], check=False).stdout
            for name, rx in PATTERNS.items():
                n = len(rx.findall(blob))
                if n:
                    counts[name] = counts.get(name, 0) + n
    msgs = {"data-file": "데이터 형식 파일", "large-file": "1 MB 넘는 파일",
            "approval-number": "승인번호 형식 문자열", "resident-number": "주민번호 형식 문자열"}
    return [Finding("reject", r, f"{msgs[r]} {n}건 (내용은 표시하지 않음)", n) for r, n in counts.items()]


def trailers(repo, commit, key="Approved-by") -> set[str]:
    msg = git(repo, "log", "-1", "--format=%B", commit)
    return {m.strip() for m in re.findall(rf"^{key}:\s*(\S+)", msg, re.M)}


def approvals(repo, commits, model: Model) -> dict[str, set[str]]:
    """commit -> people who approved it (its own trailers, and owners who merged it)."""
    appr = {c: trailers(repo, c) for c in commits}
    for m in commits:
        parents = git(repo, "log", "-1", "--format=%P", m).split()
        if len(parents) < 2:
            continue
        merger = model.person_of_author(git(repo, "log", "-1", "--format=%an", m).strip())
        given = trailers(repo, m) | ({merger} if merger and merger != BOT else set())
        for c in git(repo, "rev-list", f"{parents[0]}..{parents[1]}").split():
            appr.setdefault(c, set()).update(given)
    return appr


GEN_RE = re.compile(r"(<!-- ws:([\w-]+) -->).*?(<!-- /ws:\2 -->)", re.S)


def strip_generated(text: str | None) -> str:
    return GEN_RE.sub(r"\1\3", text or "")


def show(repo, rev_path: str) -> str | None:
    p = run(["git", "-C", str(repo), "show", rev_path], check=False)
    return p.stdout if p.returncode == 0 else None


def own_variants_only(repo, c, path, who) -> bool:
    """True if a variants.toml change touches only entries whose author is `who`."""
    old = {v["id"]: v for v in tomllib.loads(show(repo, f"{c}^:{path}") or "").get("variant", [])}
    new = {v["id"]: v for v in tomllib.loads(show(repo, f"{c}:{path}") or "").get("variant", [])}
    touched = [i for i in old.keys() | new.keys() if old.get(i) != new.get(i)]
    # no entry changed in meaning (comments or formatting only), or only the author's own entries changed
    return all((new.get(i) or old.get(i)).get("author") == who for i in touched)


def ownership_findings(repo, commits, model: Model) -> list[Finding]:
    out, appr = [], approvals(repo, commits, model)
    for c in commits:
        if len(git(repo, "log", "-1", "--format=%P", c).split()) > 1:
            continue
        author = git(repo, "log", "-1", "--format=%an", c).strip()
        who = model.person_of_author(author)
        if who is None:
            out.append(Finding("reject", "roster", f"{c[:7]}: 작성자 '{author}'가 roster.toml에 없음"))
            continue
        for status, path in changed(repo, c):
            own = model.owner_of(path)
            if own is None or own[2] in (None, who) or own[2] in appr.get(c, set()):
                if own is None and path.startswith("src/") and status == "A":
                    out.append(Finding("warn", "unowned", f"{path}: 어느 컴포넌트에도 속하지 않은 코드"))
                continue
            if status == "M" and strip_generated(show(repo, f"{c}^:{path}")) == strip_generated(
                    show(repo, f"{c}:{path}")):
                continue  # only the generated blocks changed (ws render)
            if re.fullmatch(r"components/[^/]+/variants\.toml", path) and own_variants_only(repo, c, path, who):
                continue  # registering or revising one's own variant
            kind, oid, owner = own
            label = {"variant": "변형본", "experiment": "실험 카드", "component": "컴포넌트",
                     "project": "프로젝트 파일"}[kind]
            out.append(Finding("reject", "owner-approval",
                               f"{c[:7]} {path}: {label} {oid}의 담당({model.name(owner)}) 승인 필요 "
                               f"(Approved-by: {owner})"))
    return out


def version_findings(repo, old, new, model_old: Model | None, model_new: Model) -> list[Finding]:
    if model_old is None:
        return []
    out = []
    files = set(git(repo, "diff", "--name-only", old, new).split()) if old != ZERO else set()
    for cid, c in model_new.components.items():
        before = model_old.components.get(cid, {}).get("version")
        if before and before != c.get("version") and f"components/{cid}/decisions.md" not in files:
            out.append(Finding("reject", "version-decision",
                               f"{cid}: 버전 {before} → {c.get('version')} 인데 decisions.md에 결정 기록이 없음"))
    return out


def used_variant_ids(ws) -> set[str]:
    ids = set()
    if ws is None:
        return ids
    for mf in (ws.root / ws.cfg["hub"]["runs"]).glob("*/*/manifest.json"):
        try:
            uses = json.loads(mf.read_text()).get("uses", {})
        except (OSError, ValueError):
            continue
        ids.update(v for v in uses.values() if isinstance(v, str))
    return ids


def variant_findings(model_old, model_new, ws) -> list[Finding]:
    if model_old is None:
        return []
    used, out = used_variant_ids(ws), []
    old = {v["id"]: v for _, v in model_old.variants()}
    for _, v in model_new.variants():
        if v["id"] in old and v["id"] in used and old[v["id"]].get("paths") != v.get("paths"):
            out.append(Finding("reject", "variant-immutable",
                               f"{v['id']}: 실험에 쓰인 변형본은 고칠 수 없음. 새 수정 번호(.N)로 등록할 것"))
    return out


def generated_findings(tree: Tree) -> list[Finding]:
    out = []
    model = Model(tree)
    for path, text in render_all(tree, model).items():
        if (tree.read(path) or "") != text:
            out.append(Finding("warn", "generated-stale", f"{path}: 자동 생성 부분이 최신이 아님 (ws render)"))
    return out


ID_RE = re.compile(r"\b(sk|wf|ev)-([DP])\d+\b")
ID_HOME = {"sk": "skeleton", "wf": "workflow", "ev": "evaluation"}


def id_findings(tree: Tree) -> list[Finding]:
    """Pages and cards cite decisions as [sk-D6] and proposals as [wf-P1]; each id must exist where it points."""
    defined = set()
    for cid in ID_HOME.values():
        for line in (tree.read(f"components/{cid}/decisions.md") or "").splitlines():
            m = re.match(r"- \d{4}-\d{2}-\d{2} \[((?:sk|wf|ev)-D\d+)\]", line)
            if m:
                defined.add(m.group(1))
        for line in (tree.read(f"components/{cid}/proposals/README.md") or "").splitlines():
            m = re.match(r"\|\s*((?:sk|wf|ev)-P\d+)\s*\|", line)
            if m:
                defined.add(m.group(1))
    out = []
    pages = [f for f in tree.files() if re.fullmatch(r"(components/[^/]+|experiments/[^/]+)/README\.md", f)]
    for f in pages:
        missing = sorted({m.group(0) for m in ID_RE.finditer(tree.read(f) or "")} - defined)
        if missing:
            out.append(Finding("warn", "decision-id", f"{f}: {', '.join(missing)}가 decisions.md나 proposals/README.md에 없음"))
    return out


def check_push(repo, old, new, ref, ws=None) -> list[Finding]:
    findings = []
    if ref.startswith("refs/heads/candidate/") and old != ZERO:
        return [Finding("reject", "candidate-immutable", f"{ref}: candidate ref는 바꾸거나 지울 수 없음")]
    if new == ZERO:
        if ref == "refs/heads/main":
            return [Finding("reject", "main-delete", "main은 지울 수 없음")]
        return []
    model_new = Model(Tree(repo, new))
    commits = commits_in(repo, old, new)
    findings += data_findings(repo, commits, model_new)
    if ref == "refs/heads/main":
        if old != ZERO and run(["git", "-C", str(repo), "merge-base", "--is-ancestor", old, new],
                               check=False).returncode != 0:
            findings.append(Finding("reject", "non-fast-forward", "main 강제 덮어쓰기 금지"))
        model_old = Model(Tree(repo, old)) if old != ZERO else None
        findings += ownership_findings(repo, commits, model_new)
        findings += version_findings(repo, old, new, model_old, model_new)
        findings += variant_findings(model_old, model_new, ws)
        findings += generated_findings(Tree(repo, new)) + id_findings(Tree(repo, new))
    else:
        for c in commits:
            author = git(repo, "log", "-1", "--format=%an", c).strip()
            if model_new.person_of_author(author) is None:
                findings.append(Finding("warn", "roster", f"{c[:7]}: 작성자 '{author}'가 roster.toml에 없음"))
    return findings


# ---------------------------------------------------------------- render (generated blocks)

def table(rows, header):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def replace_block(text: str, name: str, content: str) -> str:
    begin, end = f"<!-- ws:{name} -->", f"<!-- /ws:{name} -->"
    i, j = text.find(begin), text.find(end)
    if i < 0 or j < 0:
        return text
    return text[: i + len(begin)] + "\n" + content.rstrip() + "\n" + text[j:]


def card_uses(card) -> dict:
    u = card.get("uses") or {}
    return u if isinstance(u, dict) else {}


def uses_values(value) -> list[str]:
    return value if isinstance(value, list) else [value] if value else []


def render_all(tree: Tree, model: Model) -> dict[str, str]:
    out = {}
    readme = tree.read("README.md")
    if readme:
        rows = []
        for cid, c in sorted(model.components.items(), key=lambda kv: kv[1].get("order", 99)):
            rows.append([f"[{c.get('title', cid)}](components/{cid}/README.md)", c.get("decides", ""),
                         model.name(c.get("owner")), f"`{c.get('version', '')}`", c.get("status", ""),
                         c.get("last_reviewed", "")])
        text = replace_block(readme, "components", table(rows, ["컴포넌트", "무엇을 정하나", "담당", "버전", "상태",
                                                                  "마지막 검토"]))
        rows = []
        for eid, e in sorted(model.cards.items(), reverse=True):
            rows.append([f"[{eid}](experiments/{eid}/README.md)", e.get("question", ""), model.name(e.get("owner")),
                         e.get("kind", ""), e.get("status", "")])
        text = replace_block(text, "experiments", table(rows, ["실험", "질문", "담당", "종류", "상태"]))
        out["README.md"] = text
    for cid, c in model.components.items():
        path = f"components/{cid}/README.md"
        text = tree.read(path) or ""
        rows = []
        for eid, e in sorted(model.cards.items(), reverse=True):
            vals = uses_values(card_uses(e).get(cid))
            if vals:
                rows.append([f"[{eid}](../../experiments/{eid}/README.md)", ", ".join(f"`{v}`" for v in vals),
                             e.get("status", "")])
        text = replace_block(text, "used-by", table(rows, ["실험", "쓰는 버전", "상태"]) if rows else "_아직 없음_")
        rows = [[f"`{v['id']}`", model.name(v.get("author")), v.get("status", ""), v.get("reason", "")]
                for v in c["_variants"]]
        text = replace_block(text, "variants", table(rows, ["변형본", "작성자", "상태", "왜"]) if rows else "_없음_")
        lines = [l for l in (tree.read(f"components/{cid}/decisions.md") or "").splitlines()
                 if re.match(r"- \d{4}-\d{2}-\d{2}", l)]
        text = replace_block(text, "decisions", "\n".join(lines[-3:][::-1]) or "_없음_")
        out[path] = text
    index = tree.read("experiments/README.md")
    if index:
        rows = [[f"[{eid}]({eid}/README.md)", model.name(e.get("owner")), e.get("kind", ""), e.get("status", ""),
                 e.get("base_epoch", "")] for eid, e in sorted(model.cards.items(), reverse=True)]
        text = replace_block(index, "cards", table(rows, ["실험", "담당", "종류", "상태", "base epoch"]))
        carded = {str(e.get("matrix", "")) for e in model.cards.values()}
        carded |= {f"experiments/{a}.toml" for e in model.cards.values() for a in (e.get("aliases") or [])}
        legacy = [f for f in tree.files() if re.fullmatch(r"experiments/[^/]+\.(toml|env)", f) and f not in carded]
        text = replace_block(text, "legacy", "\n".join(f"- `{f}`" for f in legacy) or "_없음_")
        out["experiments/README.md"] = text
    return out


def cmd_render(a):
    root = Path(git(".", "rev-parse", "--show-toplevel").strip())
    tree = Tree(root=root)
    for path, text in render_all(tree, Model(tree)).items():
        if (root / path).read_text() != text:
            (root / path).write_text(text)
            print(f"updated {path}")


# ---------------------------------------------------------------- workstation

class Workstation:
    def __init__(self, root: Path):
        self.root = root
        self.cfg = tomllib.loads((root / "ws.toml").read_text())
        h = self.cfg["hub"]
        self.hub = root / h["repo"]
        self.main = root / h["main_checkout"]
        self.status = root / h["status"]
        self.runs = root / h["runs"]
        self.state_path = root / h["sync_state"]
        self.log_path = root / h["sync_log"]
        self.quarantine = root / h["quarantine"]
        self.work = root / h["sync_work"]
        self.github = self.cfg["github"]["url"]

    def state(self) -> dict:
        try:
            return json.loads(self.state_path.read_text())
        except (OSError, ValueError):
            return {}

    def log(self, line: str):
        with self.log_path.open("a") as f:
            f.write(f"{now()}  {line}\n")


def find_ws(start: Path | None = None) -> Workstation | None:
    env = os.environ.get("WS_ROOT")
    if env:
        return Workstation(Path(env))
    p = (start or Path.cwd()).resolve()
    for d in [p, *p.parents]:
        if (d / "ws.toml").is_file():
            return Workstation(d)
    return None


def need_ws() -> Workstation:
    ws = find_ws()
    if ws is None:
        raise SystemExit("ws.toml을 찾을 수 없음: 이 명령은 워크스테이션에서만 실행")
    return ws


# ---------------------------------------------------------------- status

def branch_rows(ws: Workstation, model: Model):
    rows = []
    fmt = "%(refname:short)\t%(objectname)\t%(committerdate:short)\t%(authorname)\t%(subject)"
    for line in git(ws.hub, "for-each-ref", f"--format={fmt}", "refs/heads/wip", "refs/heads/lap",
                    "refs/heads/land", "refs/heads/candidate").splitlines():
        ref, sha, date, author, subject = line.split("\t", 4)
        ahead_behind = git(ws.hub, "rev-list", "--left-right", "--count", f"{sha}...main").split()
        files = git(ws.hub, "diff", "--name-only", f"main...{sha}").split()
        comps = sorted({(model.owner_of(f) or ("", "-", ""))[1] for f in files} - {"-"})
        origin = {"wip": "워크스테이션", "lap": "노트북", "land": "노트북 (병합 요청)",
                  "candidate": "고정 후보"}[ref.split("/")[0]]
        pid = model.person_of_author(author)
        rows.append([f"`{ref}`", model.name(pid) if pid else author, origin,
                     ", ".join(comps) or "-", f"+{ahead_behind[0]} / -{ahead_behind[1]}", date, subject[:60]])
    return rows


def manifests(ws: Workstation) -> list[dict]:
    out = []
    for mf in sorted(ws.runs.glob("*/*/manifest.json")):
        try:
            out.append(json.loads(mf.read_text()))
        except (OSError, ValueError):
            pass
    return out


def matrix_cells(tree: Tree, path: str | None) -> int | None:
    text = tree.read(path) if path else None
    if not text:
        return None
    exp = tomllib.loads(text)
    n = 1
    for v in (exp.get("matrix") or {}).values():
        n *= len(v) if isinstance(v, list) else 1
    return n * max(1, len(exp.get("variant", [])))


def build_status(ws: Workstation) -> str:
    tree = Tree(ws.hub, "main")
    model = Model(tree)
    state = ws.state()
    head = git(ws.hub, "log", "-1", "--format=%h %cd %s", "--date=format:%Y-%m-%d %H:%M", "main").strip()
    L = [f"# 상태 (STATUS)", "",
         f"자동 생성: {now()} · `ws status` · 손으로 고치지 말 것. 결과 수치는 넣지 않음 (진행 상황과 브랜치만).", "",
         f"- 기준(main): `{head}`",
         f"- 마지막 동기화: {state.get('last_sync', '없음')}", ""]

    alerts = []
    for r in state.get("rejected", []):
        alerts.append(f"노트북 브랜치 `{r['ref']}` 거부됨: {', '.join(r['rules'])} (격리 보관, 담당자 확인)")
    for ref in git(ws.hub, "for-each-ref", "--format=%(refname)", "refs/stray").split():
        alerts.append(f"GitHub `main`에 허브에 없는 commit이 push됨 → `{ref}`에 보관하고 덮어씀 "
                      f"(PI가 확인 후 `land/`로 다시 올리거나 버리고, ref를 지움)")
    for n in state.get("needs_owner", []):
        alerts.append(f"`{n['ref']}` 자동 병합 보류: 담당자 승인 필요 ({', '.join(n['rules'])})")
    for n in state.get("needs_rebase", []):
        alerts.append(f"`{n['ref']}` 자동 병합 실패: main과 충돌, rebase 필요")
    for cid, c in model.components.items():
        lr = c.get("last_reviewed")
        try:
            age = (dt.date.today() - dt.date.fromisoformat(str(lr))).days
        except ValueError:
            age = None
        if age is not None and age > STALE_DAYS:
            alerts.append(f"{c.get('title', cid)} 페이지를 {age}일 동안 검토하지 않음 (담당: {model.name(c.get('owner'))})")
    L += ["## 주의", ""] + ([f"- {a}" for a in alerts] or ["- 없음"]) + [""]

    rows = [[c.get("title", cid), model.name(c.get("owner")), f"`{c.get('version')}`", c.get("status", ""),
             c.get("last_reviewed", ""), len(c["_variants"])]
            for cid, c in sorted(model.components.items(), key=lambda kv: kv[1].get("order", 99))]
    L += ["## 컴포넌트", "", table(rows, ["컴포넌트", "담당", "버전", "상태", "마지막 검토", "변형본"]), ""]

    mans = manifests(ws)
    rows = []
    for eid, e in sorted(model.cards.items(), reverse=True):
        mine = [m for m in mans if m.get("card") == eid]
        total = matrix_cells(tree, e.get("matrix"))
        done = len({m["cell"] for m in mine if m.get("status") == "done"})
        running = len({m["cell"] for m in mine if m.get("status") == "running"})
        prog = f"{done}/{total} cell 완료" if total else f"{done} cell 완료"
        if running:
            prog += f", {running} 실행 중"
        last = max((m.get("started", "") for m in mine), default="")
        uses = ", ".join(f"{k}={' / '.join(uses_values(v))}" for k, v in card_uses(e).items())
        rows.append([eid, model.name(e.get("owner")), e.get("kind", ""), e.get("status", ""), e.get("base_epoch", ""),
                     uses, prog, last[:10]])
    L += ["## 실험", "", table(rows, ["실험", "담당", "종류", "상태", "base epoch", "쓰는 버전", "진행", "마지막 실행"]), ""]
    carded = {a for e in model.cards.values() for a in (e.get("aliases") or [])} | set(model.cards)
    loose = sorted({m.get("experiment") for m in mans if m.get("card") not in model.cards} - carded - {None})
    legacy = [f for f in tree.files() if re.fullmatch(r"experiments/[^/]+\.toml", f)
              and Path(f).stem not in carded]
    if legacy or loose:
        L += ["카드로 옮기지 않은 실험: " + ", ".join(f"`{f}`" for f in legacy + loose), ""]

    L += ["## 진행 중인 작업 (브랜치)", ""]
    rows = branch_rows(ws, model)
    L += [table(rows, ["브랜치", "작성자", "출처", "건드린 곳", "main 대비", "마지막 commit", "메시지"]) if rows
          else "_없음_", ""]

    rows = []
    for cid, v in model.variants():
        users = [eid for eid, e in model.cards.items() if v["id"] in uses_values(card_uses(e).get(cid))]
        rows.append([f"`{v['id']}`", cid, model.name(v.get("author")), v.get("status", ""), ", ".join(users) or "-"])
    for eid, e in model.cards.items():
        for cid, val in card_uses(e).items():
            for x in uses_values(val):
                if str(x).startswith("candidate/"):
                    rows.append([f"`{x}`", cid, model.name(str(x).split("/")[1]), "고정 후보 (등록 안 됨)", eid])
    L += ["## 변형본과 후보", "", table(rows, ["id", "컴포넌트", "작성자", "상태", "쓰는 실험"]) if rows else "_없음_", ""]

    rows = []
    for cid, c in model.components.items():
        for line in section(c["_body"], "요청"):
            m = re.match(r"→\s*(\S+?):\s*(.*)", line)
            if m:
                target = model.components.get(m.group(1), {}).get("title", m.group(1))
                text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", m.group(2))  # links are relative to the page
                rows.append([c.get("title", cid), target, text])
    L += ["## 열린 요청", "", table(rows, ["보낸 곳", "받는 곳", "내용"]) if rows else "_없음_", ""]

    dec = []
    for f in [x for x in tree.files() if x.endswith("decisions.md")]:
        for line in (tree.read(f) or "").splitlines():
            m = re.match(r"- (\d{4}-\d{2}-\d{2})\s+(.*)", line)
            if m:
                dec.append((m.group(1), f.split("/")[1] if f.startswith("components/") else "프로젝트", m.group(2)))
    dec.sort(reverse=True)
    short = lambda t: t if len(t) <= 140 else t[:139] + "…"
    L += ["## 최근 결정", "", table([[d, w, short(t)] for d, w, t in dec[:8]], ["날짜", "어디", "결정"]), ""]

    L += ["## 동기화", "",
          f"- 마지막 동기화: {state.get('last_sync', '없음')}",
          f"- 가져온 노트북 브랜치: {len(state.get('imported', []))}개 · 병합: {len(state.get('landed', []))}개 · "
          f"거부: {len(state.get('rejected', []))}개",
          f"- 오류: {', '.join(state.get('errors', [])) or '없음'}", ""]
    return "\n".join(L)


def scan_text(text: str) -> list[str]:
    return [name for name, rx in PATTERNS.items() if rx.search(text)]


def cmd_status(a):
    ws = need_ws()
    text = build_status(ws)
    hits = scan_text(text)
    if hits:
        raise SystemExit(f"STATUS에 금지 패턴: {hits}")
    out = Path(a.out) if a.out else ws.status
    out.write_text(text)
    print(f"wrote {out}")


# ---------------------------------------------------------------- hooks

def print_findings(findings, prefix=""):
    for f in findings:
        print(f"{prefix}{f}", file=sys.stderr)
        if f.level == "reject":
            print(f"WS-REJECT rule={f.rule} count={f.count}", file=sys.stderr)


def hook_pre_receive():
    ws = find_ws()
    repo = Path.cwd()
    bad = False
    for line in sys.stdin.read().splitlines():
        old, new, ref = line.split()
        findings = check_push(repo, old, new, ref, ws)
        print_findings(findings, prefix=f"{ref}: ")
        bad |= any(f.level == "reject" for f in findings)
    if bad:
        print("\n거부됨. 규칙: AGENTS.md / CONTRIBUTING.md", file=sys.stderr)
        sys.exit(1)


def hook_post_receive():
    ws = find_ws()
    if ws is None:
        return
    updated = [l.split()[2] for l in sys.stdin.read().splitlines()]
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    if "refs/heads/main" in updated and ws.main.exists():
        run(["git", "-C", str(ws.main), "fetch", "-q", "origin"], env=env)
        run(["git", "-C", str(ws.main), "reset", "-q", "--hard", "origin/main"], env=env)
    ws.status.write_text(build_status(ws))


def hook_pre_push(remote_name, remote_url):
    model = Model(Tree(root=Path(git(".", "rev-parse", "--show-toplevel").strip())))
    me = model.person_of_author(git(".", "config", "user.name").strip())
    to_github = "github.com" in remote_url
    on_ws = find_ws() is not None
    bad = False
    for line in sys.stdin.read().splitlines():
        lref, lsha, rref, rsha = line.split()
        if to_github and on_ws:
            print("워크스테이션 clone은 GitHub로 직접 push하지 않음 (허브: shared/repo.git)", file=sys.stderr)
            bad = True
            continue
        if to_github and not re.match(rf"refs/heads/(lap|land)/{re.escape(me or '?')}/", rref):
            print(f"노트북에서는 lap/{me}/... 또는 land/{me}/... 로만 push ({rref} 불가)", file=sys.stderr)
            bad = True
            continue
        if lsha == ZERO:
            continue
        commits = git(".", "rev-list", lsha, "--not", "--remotes").split()
        findings = data_findings(".", commits, model)
        print_findings(findings)
        bad |= any(f.level == "reject" for f in findings)
    if bad:
        sys.exit(1)


def cmd_hook(a):
    if a.name == "pre-receive":
        hook_pre_receive()
    elif a.name == "post-receive":
        hook_post_receive()
    elif a.name == "pre-push":
        hook_pre_push(*a.args[:2])


# ---------------------------------------------------------------- sync

def parse_rejects(stderr: str) -> list[str]:
    return sorted({f"{m.group(1)}×{m.group(2)}" for m in re.finditer(r"WS-REJECT rule=(\S+) count=(\d+)", stderr)})


def cmd_sync(a):
    ws = need_ws()
    st = {"last_sync": now(), "imported": [], "rejected": [], "landed": [], "needs_owner": [], "needs_rebase": [],
          "stray": [], "errors": []}
    q = ws.quarantine
    if not q.exists():
        run(["git", "init", "-q", "--bare", str(q)])
    try:
        git(q, "fetch", "-q", "--prune", ws.github, "+refs/heads/lap/*:refs/q/lap/*",
            "+refs/heads/land/*:refs/q/land/*")
        if git(q, "ls-remote", ws.github, "refs/heads/main").strip():
            git(q, "fetch", "-q", ws.github, "+refs/heads/main:refs/q/gh-main")
    except SystemExit as e:
        st["errors"].append("GitHub fetch 실패")
        ws.state_path.write_text(json.dumps(st, ensure_ascii=False, indent=1))
        raise e
    git(q, "fetch", "-q", "--prune", str(ws.hub), "+refs/heads/*:refs/hub/*")

    # 1. import laptop refs through the hub's pre-receive hook
    qrefs = dict(l.split()[::-1] for l in git(q, "for-each-ref", "--format=%(objectname) %(refname)",
                                                "refs/q/lap", "refs/q/land").splitlines())
    hubrefs = dict(l.split()[::-1] for l in git(ws.hub, "for-each-ref", "--format=%(objectname) %(refname)",
                                                  "refs/heads/lap", "refs/heads/land").splitlines())
    for qref, sha in sorted(qrefs.items()):
        name = qref.removeprefix("refs/q/")
        if hubrefs.get(f"refs/heads/{name}") == sha:
            continue
        p = run(["git", "-C", str(q), "push", str(ws.hub), f"+{qref}:refs/heads/{name}"], check=False)
        if p.returncode == 0:
            st["imported"].append(name)
            ws.log(f"import {name} {sha[:7]}")
        else:
            st["rejected"].append({"ref": name, "rules": parse_rejects(p.stderr)})
            ws.log(f"reject {name} {sha[:7]} {' '.join(parse_rejects(p.stderr))}")
    for href in hubrefs:
        name = href.removeprefix("refs/heads/")
        if f"refs/q/{name}" not in qrefs:
            git(ws.hub, "update-ref", "-d", href)
            ws.log(f"prune {name} (gone from GitHub)")

    # 2. land: merge land/* into main when the rules pass
    if not ws.work.exists():
        run(["git", "clone", "-q", str(ws.hub), str(ws.work)])
        git(ws.work, "config", "user.name", BOT)
        git(ws.work, "config", "user.email", "ws-sync@workstation.invalid")
    git(ws.work, "fetch", "-q", "--prune", "origin")
    for ref in git(ws.hub, "for-each-ref", "--format=%(refname:short)", "refs/heads/land").split():
        git(ws.work, "checkout", "-q", "-B", "main", "origin/main")
        old = git(ws.work, "rev-parse", "HEAD").strip()
        if run(["git", "-C", str(ws.work), "merge-base", "--is-ancestor", f"origin/{ref}", "HEAD"],
               check=False).returncode == 0:  # landed before: only clean up
            git(ws.hub, "update-ref", "-d", f"refs/heads/{ref}")
            run(["git", "-C", str(ws.hub), "push", "-q", ws.github, f":refs/heads/{ref}"], check=False)
            continue
        m = run(["git", "-C", str(ws.work), "merge", "--no-ff", "-q", "-m", f"Land {ref} (ws sync)",
                 f"origin/{ref}"], check=False)
        if m.returncode != 0:
            git(ws.work, "merge", "--abort", check=False)
            st["needs_rebase"].append({"ref": ref})
            ws.log(f"conflict {ref}")
            continue
        new = git(ws.work, "rev-parse", "HEAD").strip()
        findings = [f for f in check_push(ws.work, old, new, "refs/heads/main", ws)
                    if f.level == "reject" and f.rule != "non-fast-forward"]
        if findings:
            st["needs_owner"].append({"ref": ref, "rules": sorted({f.rule for f in findings})})
            ws.log(f"hold {ref} {' '.join(sorted({f.rule for f in findings}))}")
            continue
        p = run(["git", "-C", str(ws.work), "push", "-q", "origin", "HEAD:main"], check=False)
        if p.returncode != 0:
            st["needs_owner"].append({"ref": ref, "rules": parse_rejects(p.stderr) or ["hub-hook"]})
            continue
        st["landed"].append(ref)
        ws.log(f"land {ref} -> main {new[:7]}")
        git(ws.hub, "update-ref", "-d", f"refs/heads/{ref}")
        run(["git", "-C", str(ws.hub), "push", "-q", ws.github, f":refs/heads/{ref}"], check=False)

    # 3. stray commits pushed straight to GitHub main
    gh = git(q, "rev-parse", "-q", "--verify", "refs/q/gh-main", check=False).strip()
    hub_main = git(ws.hub, "rev-parse", "main").strip()
    if gh and gh != hub_main and run(["git", "-C", str(q), "merge-base", "--is-ancestor", gh, "refs/hub/main"],
                                     check=False).returncode != 0:
        name = f"refs/stray/{dt.datetime.now():%Y%m%d-%H%M}-main"
        git(ws.hub, "fetch", "-q", str(q), f"refs/q/gh-main:{name}")
        st["stray"].append({"ref": name, "when": now()})
        ws.log(f"stray GitHub main {gh[:7]} saved as {name}")

    # 4. mirror out: main, wip/*, candidate/* (the hub is the truth)
    run(["git", "-C", str(ws.hub), "push", "-q", "--force", ws.github, "refs/heads/main:refs/heads/main"])
    run(["git", "-C", str(ws.hub), "push", "-q", "--force", "--prune", ws.github,
         "refs/heads/wip/*:refs/heads/wip/*"])
    run(["git", "-C", str(ws.hub), "push", "-q", ws.github, "refs/heads/candidate/*:refs/heads/candidate/*"],
        check=False)

    # 5. status: workstation file, and an orphan `status` branch on GitHub
    ws.state_path.write_text(json.dumps(st, ensure_ascii=False, indent=1))
    text = build_status(ws)
    if scan_text(text):
        st["errors"].append("STATUS 금지 패턴")
    else:
        ws.status.write_text(text)
        blob = git(ws.hub, "hash-object", "-w", "--stdin", input=text).strip()
        tree = git(ws.hub, "mktree", input=f"100644 blob {blob}\tSTATUS.md\n").strip()
        env = {**os.environ, "GIT_AUTHOR_NAME": BOT, "GIT_AUTHOR_EMAIL": "ws-sync@workstation.invalid",
               "GIT_COMMITTER_NAME": BOT, "GIT_COMMITTER_EMAIL": "ws-sync@workstation.invalid"}
        commit = git(ws.hub, "commit-tree", tree, "-m", f"STATUS {now()} (ws sync)", env=env).strip()
        run(["git", "-C", str(ws.hub), "push", "-q", "--force", ws.github, f"{commit}:refs/heads/status"])
    ws.state_path.write_text(json.dumps(st, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in st.items() if v}, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- new-exp, variant

CARD = """---
id: {id}
title: {title}
owner: {owner}
status: planned
kind: {kind}
question: ""
base_epoch: {epoch}
uses: {{skeleton: {sk}, workflow: {wf}, evaluation: {ev}}}
axes: []
metric: ""
matrix: experiments/{id}/matrix.toml
inputs: []
created: {date}
---

# {title}

## 질문과 이유

## 설계
- 바꾸는 것(axes):
- 고정하는 것: base epoch `{epoch}`의 설정

## 결과 (문장으로만, 수치는 IRB 확인 전까지 shared/results/에)

## 결론과 다음 단계
"""


def repo_root() -> Path:
    return Path(git(".", "rev-parse", "--show-toplevel").strip())


def cmd_new_exp(a):
    root = repo_root()
    model = Model(Tree(root=root))
    me = a.owner or model.person_of_author(git(root, "config", "user.name").strip())
    eid = f"{today()}-{a.slug}"
    d = root / "experiments" / eid
    if d.exists():
        raise SystemExit(f"{d} already exists")
    epoch = next((e for e in model.epochs if e.get("status") == "current"), {})
    comps = epoch.get("components", {})
    d.mkdir(parents=True)
    (d / "README.md").write_text(CARD.format(id=eid, title=a.title or a.slug, owner=me, kind=a.kind,
                                             epoch=epoch.get("id", ""), sk=comps.get("skeleton", ""),
                                             wf=comps.get("workflow", ""), ev=comps.get("evaluation", ""),
                                             date=today()))
    src = root / a.from_ if a.from_ else None
    (d / "matrix.toml").write_text(src.read_text() if src else 'task = "icc_recurrence"\nworkflow = "vanilla"\n'
                                   'harness = "claude_code"\nmodel = "qwen38_27b"\nrepeats = 3\n\n[matrix]\n')
    cmd_render(a)
    print(f"created experiments/{eid}/ (README.md, matrix.toml)")


def cmd_variant(a):
    root = repo_root()
    model = Model(Tree(root=root))
    if a.action == "list":
        for cid, v in model.variants():
            print(f"{v['id']:40} {cid:12} {v.get('author', ''):14} {v.get('status', '')}")
        return
    if a.component not in model.components:
        raise SystemExit(f"unknown component {a.component!r}")
    me = a.author or model.person_of_author(git(root, "config", "user.name").strip())
    vid = f"{a.base}+{me}-{a.slug}.1"
    path = root / "components" / a.component / "variants.toml"
    text = path.read_text() if path.exists() else ""
    paths = ", ".join(json.dumps(p, ensure_ascii=False) for p in (a.paths or []))
    text += (f'\n[[variant]]\nid = "{vid}"\nbase = "{a.base}"\nauthor = "{me}"\nstatus = "trial"\n'
             f'created = "{today()}"\npaths = [{paths}]\nentry = {json.dumps(a.entry or "", ensure_ascii=False)}\n'
             f'reason = {json.dumps(a.reason or "", ensure_ascii=False)}\n')
    path.write_text(text)
    cmd_render(a)
    print(f"registered {vid} in components/{a.component}/variants.toml")


# ---------------------------------------------------------------- phi-check, install, legacy runs

def cmd_phi_check(a):
    root = repo_root()
    model = Model(Tree(root=root))
    paths = a.paths or git(root, "ls-files").splitlines()
    bad = 0
    for p in paths:
        f = root / p
        if not f.is_file() or model.allowed_data(p):
            continue
        hits = []
        if f.suffix.lower() in DATA_EXT:
            hits.append("data-file")
        if f.stat().st_size > MAX_BYTES:
            hits.append("large-file")
        else:
            hits += scan_text(f.read_text(errors="ignore"))
        if hits:
            bad += 1
            print(f"{p}: {', '.join(hits)}")
    sys.exit(1 if bad else 0)


def cmd_check(a):
    root = repo_root()
    old, _, new = (a.range or "origin/main..HEAD").partition("..")
    old = git(root, "rev-parse", old).strip()
    new = git(root, "rev-parse", new or "HEAD").strip()
    findings = check_push(root, old, new, "refs/heads/main", find_ws())
    for f in findings:
        print(f)
    if not findings:
        print("ok")
    sys.exit(1 if any(f.level == "reject" for f in findings) else 0)


def cmd_install(a):
    ws = need_ws()
    root = repo_root()
    bindir = ws.root / ws.cfg["hub"]["bin"]
    bindir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(root / "tools" / "ws.py", bindir / "ws.py")
    for hook in ("pre-receive", "post-receive"):
        dst = ws.hub / "hooks" / hook
        dst.write_text(f'#!/bin/sh\nexec python3 "{bindir / "ws.py"}" hook {hook}\n')
        dst.chmod(0o755)
    print(f"installed {bindir / 'ws.py'} and hub hooks (pre-receive, post-receive)")


def cmd_import_legacy(a):
    ws = need_ws()
    mapping = dict(m.split("=", 1) for m in a.map)
    model = Model(Tree(ws.hub, "main"))
    n = 0
    for d in sorted(Path(a.runs_dir).iterdir()):
        m = re.fullmatch(r"(\d{8}-\d{4})_(.+)_c(\d+)_job(\d+)", d.name)
        if not m or m.group(2) not in mapping:
            continue
        card = mapping[m.group(2)]
        cfg_path = next(d.glob("stages/*/run_config.json"), None)
        cfg = json.loads(cfg_path.read_text()) if cfg_path else {}
        keep = {"experiment": m.group(2), "card": card, "cell": int(m.group(3)), "job": m.group(4),
                "started": cfg.get("started", ""), "harness": (cfg.get("harness") or {}).get("name"),
                "model": cfg.get("model"), "repeats": cfg.get("repeats"),
                "commit": (cfg.get("git") or {}).get("commit"), "dirty": (cfg.get("git") or {}).get("dirty"),
                "status": "done" if (d / "summary.json").exists() else "unknown",
                "base_epoch": model.cards.get(card, {}).get("base_epoch"),
                "uses": card_uses(model.cards.get(card, {})), "legacy": True, "source_dir": d.name}
        out = ws.runs / card / f"c{m.group(3)}"
        out.mkdir(parents=True, exist_ok=True)
        (out / "manifest.json").write_text(json.dumps(keep, ensure_ascii=False, indent=1))
        n += 1
    print(f"wrote {n} manifests under {ws.runs}")


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(prog="ws", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("render").set_defaults(fn=cmd_render)
    p = sub.add_parser("check"); p.add_argument("--range"); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("phi-check"); p.add_argument("paths", nargs="*"); p.set_defaults(fn=cmd_phi_check)
    p = sub.add_parser("status"); p.add_argument("--out"); p.set_defaults(fn=cmd_status)
    sub.add_parser("sync").set_defaults(fn=cmd_sync)
    sub.add_parser("install").set_defaults(fn=cmd_install)
    p = sub.add_parser("hook"); p.add_argument("name"); p.add_argument("args", nargs="*"); p.set_defaults(fn=cmd_hook)
    p = sub.add_parser("new-exp"); p.add_argument("slug"); p.add_argument("--kind", required=True,
                                                                          choices=["run", "rescore", "audit"])
    p.add_argument("--owner"); p.add_argument("--title"); p.add_argument("--from", dest="from_")
    p.set_defaults(fn=cmd_new_exp)
    p = sub.add_parser("variant"); p.add_argument("action", choices=["new", "list"])
    p.add_argument("component", nargs="?"); p.add_argument("slug", nargs="?"); p.add_argument("--base")
    p.add_argument("--author"); p.add_argument("--paths", nargs="*"); p.add_argument("--entry")
    p.add_argument("--reason"); p.set_defaults(fn=cmd_variant)
    p = sub.add_parser("import-legacy-runs"); p.add_argument("runs_dir"); p.add_argument("--map", nargs="+",
                                                                                       required=True)
    p.set_defaults(fn=cmd_import_legacy)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
