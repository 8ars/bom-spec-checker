import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from bom_checker import load, check

BASE = os.path.join(os.path.dirname(__file__), "..", "examples")

def rules(name):
    return {r.rule for r in check(load(os.path.join(BASE, name)))}

def test_sample_is_clean():
    assert check(load(os.path.join(BASE, "sample_bom.csv"))) == []

def test_risky_catches_real_cases():
    got = rules("risky_bom.csv")
    for expected in ["GH1.25与SH1.0混写", "MR30公母矛盾", "TJA1051封装后缀矛盾",
                     "采样电阻单位可疑", "功率电感单位可疑", "TVS单双向矛盾",
                     "数量为0", "位号重复", "电容耐压缺失"]:
        assert expected in got, f"missing {expected}: {got}"

if __name__ == "__main__":
    test_sample_is_clean(); test_risky_catches_real_cases(); print("OK 2 tests")
