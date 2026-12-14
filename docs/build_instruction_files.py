"""Write docs/instruction_files.html from docs/instruction_files.template.html: the instruction file of workflow vanilla
as the agent gets it (rendered from the templates), part by part with a Korean gloss. Rerun after changing a template:

  $MEDCUR_PYTHON_ENV/bin/python -I docs/build_instruction_files.py
"""
import html
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from medcurate.config import load_task  # noqa: E402
from medcurate.render import build_inputs  # noqa: E402

task = load_task("icc_recurrence")
van = build_inputs(task, "none", "claude_md", "table")                    # the default: no description, no notes
full = build_inputs(task, "DB_schema", "claude_md", "table", work_notes=True).claude_md   # both switched on
text = van.claude_md
i_out = text.index("# Required outputs")
env, out = text[:i_out].rstrip(), text[i_out:].rstrip()
notes = full[full.index("# Work notes"):full.index("# Data description")].rstrip()
data = full[full.index("# Data description"):].rstrip()
total, full_total = len(text), len(full)


def esc(t):
    return html.escape(t, quote=False)


def nlines(t):
    return len(t.splitlines())


# The data description split at its "## " headings, each with a Korean gloss.
DATA_GLOSS = [
    ("", "CSV 파일 6개가 <code>/data/raw/</code>에 있다(읽기 전용). UTF-8(BOM), 쉼표 구분, 큰따옴표로 감싼 칸. 자유 텍스트 안에 줄바꿈이 있으니 줄 단위 도구 말고 CSV parser(예: <code>pandas.read_csv</code>)로 읽어라."),
    ("Shared columns", "모든 table에 있는 column 4개: 연구별 환자 ID, 성별, 생년월일, 병원코드. <b>환자 ID가 table을 잇는 유일한 key</b>다. 방문·입원 ID와 시각은 없어서 table끼리는 환자 ID와 날짜로만 이을 수 있다."),
    ("blood_test", "검사 결과. 환자 × 검사 × 날짜마다 한 행(long format): 시행일, 검사코드, 검사명, 결과(기록 그대로), 수치값, 음성/양성. 단위와 참고치 column은 없다."),
    ("BMI", "신체 계측: BMI, 몸무게, 키. 측정 날짜 column이 없다."),
    ("image_exam", "영상 검사 한 건당 한 행: 시행일, 검사코드, 검사명, 판독문 4칸. 판독문 column 이름이 네 번 반복돼 pandas에서는 <code>검사결과</code>, <code>.1</code>, <code>.2</code>, <code>.3</code>이 되고, <code>.3</code>은 모든 행에서 비어 있다(값 수준으로 알려 준 유일한 사실)."),
    ("in_out_record", "입원·외래 임상 문서(EMR 서식) 한 건당 한 행: 작성일, 작성 진료과, 서식명, 서식 내용(자유 텍스트), 서식 구분."),
    ("pathology", "병리 검사 한 건당 한 행: 시행일, 검사코드, 검사명, 보고서(자유 텍스트)."),
    ("surgery", "수술 기록. 서식의 <b>항목마다 한 행</b>(entity-attribute-value)이라 수술 기록 하나가 여러 행에 걸친다: 작성일(수술일과 다를 수 있음), 진료과, 서식명, 항목명, 항목 내용(자유 텍스트), 서식 구분."),
]
chunks = re.split(r"\n(?=## )", data)
assert len(chunks) == len(DATA_GLOSS), [c[:30] for c in chunks]

ENV_GLOSS = """<ul>
<li>혼자, 인터넷 없는 격리 환경에서 일한다.</li>
<li>원본 데이터는 <code>/data/raw</code>에 있다(읽기 전용).</li>
<li>작업 폴더는 <code>/workspace</code>(쓰기 가능). 스크립트와 중간 파일은 여기에 둔다.</li>
<li>작업 중 질문에 답할 사람이 없다. 모호하면 합리적으로 정하고 계속한다.</li>
</ul>
<p class="muted">쓸 수 있는 Python 패키지는 알려 주지 않는다(2026-11-30에 뺌). Sandbox의 <code>python3</code>에는 pandas, numpy, scipy, pyarrow, duckdb, openpyxl이 있고, 네트워크가 없어 더 설치할 수는 없다.</p>"""
OUT_GLOSS = """<p>최종 curated dataset을 CSV 파일 하나로 <code>/workspace/output/curated_data.csv</code>에 써라.</p>
<p class="muted">이 한 문장뿐이다. 어떤 환자를 넣을지, 한 행이 무엇인지, 어떤 column을 둘지, 환자 ID column 이름, 값의 형식은 정해 주지 않는다.</p>"""
NOTES_GLOSS = """<p><code>/workspace/notes.md</code>에 작업하면서 알게 된 것, 결정과 그 이유, 한 일과 남은 일을 계속 적어라. 대화 앞부분은 요약되어 사라질 수 있으니, 이미 무엇을 했는지 헷갈리면 이 파일을 먼저 읽어라.</p>
<p class="muted">켤 때만 들어간다(<code>harness.work_notes = true</code>). 기본은 꺼져 있다.</p>"""


def row(tag, label, body_en, gloss):
    return (f'<div class="row {tag}"><div class="src min0"><div class="tag">{label}</div>'
            f'<pre><code>{esc(body_en)}</code></pre></div><div class="gloss min0">{gloss}</div></div>')


rows = [row("env", "Working environment", env, ENV_GLOSS),
        row("out", "Required outputs", out, OUT_GLOSS)]
data_rows = []
for k, (chunk, (_, gloss)) in enumerate(zip(chunks, DATA_GLOSS)):
    label = "Data description" if k == 0 else "Data description · " + chunk.splitlines()[0].lstrip("# ").split(":")[0]
    data_rows.append(row("data", label, chunk.rstrip(), f"<p>{gloss}</p>"))

pct = lambda n: f"{100 * n / full_total:.1f}"  # noqa: E731
bar = (f'<div class="bar" role="img" aria-label="둘 다 켠 지시 파일 {full_total:,}자 중 기본인 작업 환경 {len(env):,}자와 출력 요구 '
       f'{len(out):,}자, 켤 때만 들어가는 작업노트 {len(notes):,}자와 데이터 설명 {len(data):,}자">'
       f'<span class="seg env" style="width:{pct(len(env))}%"></span>'
       f'<span class="seg out" style="width:{pct(len(out))}%"></span>'
       f'<span class="seg notes opt" style="width:{pct(len(notes))}%"></span>'
       f'<span class="seg data opt" style="width:{pct(len(data))}%"></span></div>')
legend = (f'<div class="legend"><span><i class="sw env"></i>작업 환경 {nlines(env)}줄 · {len(env):,}자 (기본)</span>'
          f'<span><i class="sw out"></i>출력 요구 {nlines(out)}줄 · {len(out):,}자 (기본)</span>'
          f'<span><i class="sw notes opt"></i>작업노트 {nlines(notes)}줄 · {len(notes):,}자 (켤 때만)</span>'
          f'<span><i class="sw data opt"></i>데이터 설명 {nlines(data)}줄 · {len(data):,}자 (켤 때만)</span></div>')

PAGE = (REPO / "docs" / "instruction_files.template.html").read_text()
PAGE = (PAGE.replace("{{PROMPT}}", esc(van.prompt.strip()))
        .replace("{{BAR}}", bar).replace("{{LEGEND}}", legend)
        .replace("{{ROWS}}", "\n".join(rows))
        .replace("{{NOTES_ROW}}", row("notes", "Work notes (켤 때만)", notes, NOTES_GLOSS))
        .replace("{{DATA_ROWS}}", "\n".join(data_rows))
        .replace("{{FULL_TOTAL}}", f"{full_total:,}").replace("{{FULL_LINES}}", str(nlines(full)))
        .replace("{{TOTAL}}", f"{total:,}").replace("{{LINES}}", str(nlines(text)))
        .replace("{{PROMPT_CHARS}}", f"{len(van.prompt.strip()):,}"))
assert not re.findall(r"\{\{[A-Z_]+\}\}", PAGE), re.findall(r"\{\{[A-Z_]+\}\}", PAGE)
(REPO / "docs" / "instruction_files.html").write_text(PAGE)
print("written", len(PAGE))
