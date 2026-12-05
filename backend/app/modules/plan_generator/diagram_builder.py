"""High-resolution PNG diagram generator (Graphviz) for Supervision Plan charts & flows."""

from __future__ import annotations

from pathlib import Path

from graphviz import Digraph

CJK_FONT = "Noto Sans CJK TC"


def _create_graph(name: str, rankdir: str = "TB", dpi: int = 300) -> Digraph:
    dot = Digraph(name=name, format="png")
    dot.attr(
        rankdir=rankdir,
        dpi=str(dpi),
        bgcolor="white",
        fontname=CJK_FONT,
        nodesep="0.45",
        ranksep="0.5",
        pad="0.25",
    )
    dot.attr(
        "node",
        shape="box",
        style="rounded,filled",
        fontname=CJK_FONT,
        fontsize="11",
        color="#1F4E79",
        fillcolor="#EBF3FA",
        fontcolor="#1A1A1A",
        penwidth="1.4",
        margin="0.18,0.10",
    )
    dot.attr(
        "edge",
        fontname=CJK_FONT,
        fontsize="9.5",
        color="#3B6998",
        penwidth="1.2",
        arrowsize="0.8",
    )
    return dot


def _render_png(dot: Digraph, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # graphviz.render adds '.png' automatically when format='png'
    rendered = Path(dot.render(filename=out_path.stem, directory=str(out_path.parent), cleanup=True))
    return rendered


def build_org_chart_png(
    out_path: Path,
    *,
    has_pcm: bool,
    has_mep_equipment: bool,
    owner_label: str = "工程主辦機關",
) -> Path:
    """Generate Chapter 2 Supervision Organization Chart (strictly job titles only, no personal names)."""
    dot = _create_graph("supervision_org_chart", rankdir="TB")

    dot.node("owner", f"{owner_label}\n（起造／督導單位）", fillcolor="#1F4E79", fontcolor="white")

    if has_pcm:
        dot.node("pcm", "專案管理廠商（PCM）\n專案計畫主持人／監造督導", fillcolor="#D6E6F4")
        dot.edge("owner", "pcm")
        parent_of_director = "pcm"
    else:
        parent_of_director = "owner"

    dot.node("director", "監造單位負責人／建築師（技師）", fillcolor="#2E75B6", fontcolor="white")
    dot.node("manager", "監造主任（品管主管）", fillcolor="#D9E8F6")
    dot.edge(parent_of_director, "director")
    dot.edge("director", "manager")

    dot.node("site_civil", "現場監造人員\n（建築／土木工程師）")
    dot.node("doc_qa", "品管稽核暨文件管制人員")
    dot.node("osh", "職業安全衛生督導人員")

    dot.edge("manager", "site_civil")
    dot.edge("manager", "doc_qa")
    dot.edge("manager", "osh")

    if has_mep_equipment:
        dot.node("site_mep", "機電現場監造人員\n（水電／空調／消防／儀控）", fillcolor="#E2EFDA", color="#385723")
        dot.edge("manager", "site_mep")

    return _render_png(dot, out_path)


def build_quality_review_flow_png(out_path: Path, *, has_mep_equipment: bool) -> Path:
    """Generate Chapter 3 Quality Plan & QC Personnel Review Flowchart."""
    dot = _create_graph("quality_review_flow", rankdir="TB")

    dot.node("start", "承攬廠商提送品質計畫書\n及品管人員登錄表", fillcolor="#D9E8F6")
    dot.node("check_qc", "監造單位檢核品管人員資格、\n人數及回訓證明（表 3.3）")
    scope_note = "（含第 5-5 條機電設備測試）" if has_mep_equipment else "（標準 10 項審查重點）"
    dot.node("review", f"監造單位依表 3.1 審查品質計畫\n{scope_note}")
    dot.node("decision", "審查是否符合\n契約與綱要規定？", shape="diamond", fillcolor="#FFF2CC", color="#BF9000")
    dot.node("revise", "開立審查意見表（表 3.2）\n限期承商修正再提送", fillcolor="#FCE4D6", color="#C55A11")
    dot.node("approve", "監造單位審查簽認\n報請主辦機關核定備查", fillcolor="#E2EFDA", color="#385723")

    dot.edge("start", "check_qc")
    dot.edge("check_qc", "review")
    dot.edge("review", "decision")
    dot.edge("decision", "revise", label=" 不符（退修）")
    dot.edge("revise", "review", label=" 修正重送")
    dot.edge("decision", "approve", label=" 符合")

    return _render_png(dot, out_path)


def build_construction_review_flow_png(
    out_path: Path, *, merge_sub_plan: bool, filter_asterisks: bool
) -> Path:
    """Generate Chapter 4 Construction Plan Review Flowchart."""
    dot = _create_graph("construction_review_flow", rankdir="TB")

    dot.node("submit", "承攬廠商提送施工計畫書", fillcolor="#D9E8F6")
    t41_note = "表 4.1（濾除＊非必要項）" if filter_asterisks else "表 4.1（完整 13 大項含＊項）"
    if merge_sub_plan:
        dot.node("overall", f"整體施工計畫審查\n{t41_note}\n（分項施工計畫併入整體檢討）")
        dot.edge("submit", "overall")
        check_node = "overall"
    else:
        dot.node("overall", f"整體施工計畫審查\n依 {t41_note}")
        dot.node("subplan", "分項工程施工計畫審查\n依表 4.2（配合進度前 15 日提送）")
        dot.edge("submit", "overall")
        dot.edge("overall", "subplan")
        check_node = "subplan"

    dot.node("decision", "審查結果是否合格？", shape="diamond", fillcolor="#FFF2CC", color="#BF9000")
    dot.node("revise", "填具審查意見表\n限期修正複審", fillcolor="#FCE4D6", color="#C55A11")
    dot.node("done", "核定後納入施工計畫送審管制總表\n據以執行現場施工抽查", fillcolor="#E2EFDA", color="#385723")

    dot.edge(check_node, "decision")
    dot.edge("decision", "revise", label=" 不合格")
    dot.edge("revise", check_node, label=" 補正重審")
    dot.edge("decision", "done", label=" 合格")

    return _render_png(dot, out_path)


def build_mep_test_flow_png(out_path: Path) -> Path:
    """Generate Chapter 6 Three-Stage MEP Functional Testing Flowchart."""
    dot = _create_graph("mep_test_flow", rankdir="LR")

    dot.node("arch", "機電系統架構圖\n與測試計畫核定", fillcolor="#D9E8F6")
    dot.node("stage1", "第一階段\n單機設備測試\n（絕緣／轉向／保護）")
    dot.node("stage2", "第二階段\n系統運轉測試\n（性能曲線／TAB平衡）")
    dot.node("stage3", "第三階段\n整體功能試運轉\n（停電／火警／聯動）")
    dot.node("reports", "彙整 A–E 必交報告\n移交業主維運訓練", fillcolor="#E2EFDA", color="#385723")

    dot.edge("arch", "stage1")
    dot.edge("stage1", "stage2", label=" 合格")
    dot.edge("stage2", "stage3", label=" 合格")
    dot.edge("stage3", "reports", label=" 合格")

    return _render_png(dot, out_path)


def build_audit_7step_flow_png(out_path: Path) -> Path:
    """Generate Chapter 8 Seven-Step Quality Audit Flowchart."""
    dot = _create_graph("audit_7step_flow", rankdir="TB")

    steps = [
        ("s1", "1. 擬訂稽核計畫與發出稽核通知單（前 7 日）"),
        ("s2", "2. 召開稽核起始會議（確認範圍與基準）"),
        ("s3", "3. 執行書面文件與工地現場查證（內／外部查對表）"),
        ("s4", "4. 召開稽核後檢討會議（確認缺失事實與期限）"),
        ("s5", "5. 提報品質稽核報告與缺失改善通知單（NCR）"),
        ("s6", "6. 受稽核單位執行矯正與預防措施（附照片佐證）"),
        ("s7", "7. 監造複查確認成效並結案歸檔"),
    ]
    for idx, (nid, label) in enumerate(steps):
        fill = "#D9E8F6" if idx == 0 else ("#E2EFDA" if idx == len(steps) - 1 else "#EBF3FA")
        dot.node(nid, label, fillcolor=fill)
        if idx > 0:
            dot.edge(steps[idx - 1][0], nid)

    dot.edge("s7", "s6", label=" 複查未過退回改善", style="dashed", color="#C55A11")
    return _render_png(dot, out_path)
