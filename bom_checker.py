#!/usr/bin/env python3
"""BOM规格风险核对助手 v0.1 — 嘉立创EDA AI生态热身赛 / MiniCPM 共用核心。

输入 CSV BOM（中英文表头均可），输出风险清单（Markdown）。
只用标准库：python3 bom_checker.py examples/sample_bom.csv
"""
import csv, re, sys
from collections import Counter
from dataclasses import dataclass

ALIASES = {
    "designator": ["designator", "位号", "编号", "ref"],
    "mpn": ["mpn", "型号", "料号", "part", "name", "名称"],
    "value": ["value", "参数", "规格", "值"],
    "package": ["package", "封装", "footprint"],
    "qty": ["qty", "quantity", "数量"],
    "note": ["note", "备注", "说明", "description", "描述"],
}

@dataclass
class Risk:
    level: str  # 高/中/低
    row: int
    designator: str
    rule: str
    evidence: str
    advice: str

def norm_headers(fieldnames):
    mapping = {}
    for fn in fieldnames or []:
        key = (fn or "").strip().lower()
        for std, names in ALIASES.items():
            if key in [n.lower() for n in names]:
                mapping[fn] = std
    return mapping

def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        mapping = norm_headers(reader.fieldnames)
        rows = []
        for i, raw in enumerate(reader, start=2):
            row = {std: (raw.get(orig) or "").strip() for orig, std in mapping.items()}
            for k in ALIASES:
                row.setdefault(k, "")
            row["_line"] = i
            if any(row[k] for k in ALIASES):
                rows.append(row)
        return rows

def text(row):
    return " ".join(row[k] for k in ("mpn", "value", "package", "note")).upper()

def check(rows):
    risks = []
    def add(level, row, rule, evidence, advice):
        risks.append(Risk(level, row["_line"], row["designator"] or "-", rule, evidence, advice))

    designators = Counter(r["designator"] for r in rows if r["designator"])
    mpn_packages = {}
    for r in rows:
        t, mpn, pkg, val = text(r), r["mpn"].upper(), r["package"].upper(), r["value"]

        # 通用完整性
        if not r["mpn"]:
            add("高", r, "型号缺失", "型号列为空", "补齐制造商型号，禁止只写通用名称下单")
        if not r["package"]:
            add("中", r, "封装缺失", "封装列为空", "补齐封装；同型号不同封装后缀不可互换")
        if r["qty"] and not re.fullmatch(r"\d+", r["qty"]):
            add("中", r, "数量非整数", f"数量={r['qty']}", "数量应为正整数，检查是否把包装数写进了数量")
        if r["qty"] == "0":
            add("高", r, "数量为0", "数量=0", "确认是预留位还是漏填")
        if r["designator"] and designators[r["designator"]] > 1:
            add("高", r, "位号重复", f"位号 {r['designator']} 出现 {designators[r['designator']]} 次", "位号必须唯一，核对原理图与BOM是否同步")
        if mpn and pkg:
            if mpn in mpn_packages and mpn_packages[mpn] != pkg:
                add("高", r, "同型号多封装", f"{mpn}: {mpn_packages[mpn]} / {pkg}", "同一型号出现两种封装，逐行核对后缀")
            mpn_packages.setdefault(mpn, pkg)

        # 电阻单位：真实案例 2mΩ采样电阻误选2MΩ
        if re.search(r"\d\s*M\s*(Ω|OHM|Ohm)", val) and ("采样" in r["note"] or "SENSE" in t or "SHUNT" in t):
            add("高", r, "采样电阻单位可疑", f"参数={val} 且备注含采样", "采样电阻通常为mΩ级，确认不是把2mΩ写成2MΩ（差10^9倍）")
        if re.search(r"\d\s*m\s*(Ω|OHM)", val) and "采样" not in r["note"] and "SENSE" not in t:
            add("中", r, "毫欧电阻未注明用途", f"参数={val}", "mΩ级电阻多为采样/分流，备注用途以防误购MΩ")
        if re.search(r"R1206|1206", t) and re.search(r"\d+\s*m(Ω|OHM)", val) and "功率" not in r["note"]:
            add("低", r, "采样电阻功率未注明", f"{val} / {r['package']}", "合金采样电阻核对额定功率与温漂，不只看阻值")

        # 连接器：GH1.25 / SH1.0 间距与贴装方向
        if "GH1.25" in t or "GH-1.25" in t:
            if "SH1.0" in t or "1.0MM" in t:
                add("高", r, "GH1.25与SH1.0混写", t[:60], "GH间距1.25mm、SH间距1.0mm，不可互插，统一型号")
            if not re.search(r"卧贴|立贴|卧式|立式|HORIZONTAL|VERTICAL|WB|W|V\b", t):
                add("中", r, "GH1.25贴装方向未注明", r["mpn"], "注明卧贴/立贴，下单时逐项核对商品选项")
            pins = re.search(r"GH1\.25[-_ ]?(\d+)P", t)
            pins2 = re.search(r"(\d+)P", r["note"].upper())
            if pins and pins2 and pins.group(1) != pins2.group(1):
                add("高", r, "连接器针数不一致", f"型号{pins.group(1)}P vs 备注{pins2.group(1)}P", "以原理图针数为准修正")
        if "MR30" in t:
            if not re.search(r"MR30(PW)?[-_ ]?[MF]\b|公头|母头|公座|母座", t):
                add("中", r, "MR30公母未注明", r["mpn"], "注明MR30PW-F(母座)/MR30-M(公头)，公母买反无法对插")
            if "MR30PW-F" in t and ("公" in r["note"]):
                add("高", r, "MR30公母矛盾", f"{r['mpn']} vs 备注{r['note']}", "MR30PW-F为母座，修正备注或型号")
            if "MR30PW-M" in t and ("母" in r["note"]):
                add("高", r, "MR30公母矛盾", f"{r['mpn']} vs 备注{r['note']}", "MR30PW-M为公座，修正备注或型号")

        # 芯片封装后缀：真实案例 TJA1051TK/3/1J(HVSON8) 误选 SOIC 版
        if "TJA1051" in t:
            if "TJA1051TK" in t and "SOIC" in t:
                add("高", r, "TJA1051封装后缀矛盾", t[:60], "TJA1051TK/3/1J为HVSON8；SOIC版是TJA1051T/3/1J，二选一")
            if "TJA1051T/" in t and ("HVSON" in t or "DFN" in t):
                add("高", r, "TJA1051封装后缀矛盾", t[:60], "TJA1051T/3/1J为SOIC8；HVSON8版是TJA1051TK/3/1J")
            if "TJA1051" in mpn and not re.search(r"TJA1051T(K)?/3", mpn):
                add("中", r, "TJA1051后缀不完整", r["mpn"], "写全后缀(/3/1J等)，后缀决定封装与版本")

        # TVS：单向/双向
        if re.search(r"SMBJ\d+A\b", t) and "双向" in r["note"]:
            add("高", r, "TVS单双向矛盾", f"{r['mpn']} vs 备注双向", "SMBJxxA为单向、SMBJxxCA为双向，CAN总线通常用CA")
        if "SMBJ" in t and not re.search(r"SMBJ\d+C?A", t):
            add("中", r, "TVS型号不完整", r["mpn"], "写全击穿电压与A/CA后缀")

        # 电感：单位与封装
        if re.search(r"\d+\s*mH\b", val) and ("功率" in r["note"] or "NR25" in t or "IND-SMD" in t):
            add("高", r, "功率电感单位可疑", f"参数={val}", "贴片功率电感多为uH级，确认不是把22uH写成22mH")
        if ("NR252012" in t or "2.5" in r["package"]) and not re.search(r"uH|µH|UH", val, re.I):
            add("中", r, "电感感量缺失", f"封装={r['package']} 参数={val}", "补齐感量(uH)与饱和电流")

        # 电容耐压
        if re.match(r"C\d+", r["designator"].upper()) and re.search(r"uF|µF|nF|pF", val, re.I):
            if not re.search(r"\d+\s*V\b", t):
                add("中", r, "电容耐压缺失", f"参数={val}", "补齐耐压，至少为工作电压1.5倍")
        # 晶振负载电容
        if ("晶振" in r["note"] or "XTAL" in t or "3225" in t) and re.search(r"\d+\s*MHz", val, re.I):
            if not re.search(r"\d+\s*pF", t, re.I):
                add("低", r, "晶振负载电容未注明", f"参数={val}", "注明负载电容(如20pF)与频差(ppm)，匹配电容按此计算")
        # 极性器件
        if re.search(r"LED|二极管|钽电容|电解", r["note"]) and "极性" not in r["note"] and "+" not in r["note"]:
            add("低", r, "极性器件未注方向", r["note"], "备注极性/正负极，贴片前核对丝印")
    return risks

RULE_COUNT = 22

def render(rows, risks):
    lines = ["# BOM规格风险清单", "",
             f"共 {len(rows)} 行，命中风险 {len(risks)} 条（规则库 {RULE_COUNT} 条）。", ""]
    if not risks:
        lines.append("未发现风险。仍建议下单前人工复核封装后缀与公母/方向。")
    for level in ("高", "中", "低"):
        group = [r for r in risks if r.level == level]
        if group:
            lines += [f"## {level}风险（{len(group)}）", ""]
            for r in group:
                lines.append(f"- 第{r.row}行 `{r.designator}` **{r.rule}**：{r.evidence} → {r.advice}")
            lines.append("")
    return "\n".join(lines)

def main(argv):
    if len(argv) != 2:
        print(__doc__); return 2
    rows = load(argv[1])
    print(render(rows, check(rows)))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
