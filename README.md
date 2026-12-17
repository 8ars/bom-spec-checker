# BOM规格风险核对助手

#嘉立创EDA AI生态热身赛

面向电子硬件开发者的 BOM 核对工具：导入 CSV BOM，逐项核对型号、封装、针数、间距、贴装方向、公母与关键参数单位，输出带风险等级、证据与修正建议的清单。规则来自真实找料踩坑案例。

## 运行

```bash
python3 bom_checker.py examples/sample_bom.csv   # 正确BOM：0风险
python3 bom_checker.py examples/risky_bom.csv    # 问题BOM：命中12条
python3 tests/test_bom_checker.py                # 测试
```

只需 Python 3 标准库。CSV 表头中英文均可（位号/型号/参数/封装/数量/备注，或 designator/mpn/value/package/qty/note）。

## 已覆盖的真实案例（规则库22条）

- 2mΩ 采样电阻误写 2MΩ（单位差 10^9 倍，大小写敏感）
- TJA1051TK/3/1J（HVSON8）与 TJA1051T/3/1J（SOIC8）封装后缀混淆
- GH1.25（1.25mm）与 SH1.0（1.0mm）混写、卧贴/立贴未注明、针数不一致
- MR30PW-F 母座 / MR30 公母矛盾
- SMBJ36A 单向与 SMBJ36CA 双向 TVS 混淆
- 22uH 功率电感误写 22mH
- 位号重复、同型号多封装、数量为0、电容耐压缺失、晶振负载电容未注明等

## 路线图

- [x] v0.1 CSV 导入 + 规则引擎 + 风险清单 + 测试案例
- [ ] Excel(.xlsx) BOM 导入
- [ ] 立创编号查询与替代料建议
- [ ] MiniCPM-V 丝印识别结果与 BOM 自动比对（松果CAM到手后）
- [ ] 演示视频
