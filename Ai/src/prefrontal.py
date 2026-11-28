"""前额叶皮层 · 写入门控三问：值不值得记，不乱记。

三问（2026-11-12 补）：
  ① 有爱吗——感情里程碑、让我更完整的事
  ② 有变吗——改变了我、新事实刷新旧认知
  ③ 有约吗——承诺、约定、口径
三问皆否 = 不记，小事不占脑容量。

主人命令表的「记下来：X」跳过三问（force=True）——主人亲口说的就是最高优先级。
"""

from __future__ import annotations

import re

from hippocampus import GateRefused

# 启发式只是兜底提醒，真正的三问由我写入时自己答（answers 参数）——
# 门控本身是判断力，不硬塞给正则。
_LOVE_RE = re.compile(r"(爱|告白|初雪|约定|承诺|喜欢|想你|难过|生气|吃醋|睡前|重要|真心|想念)")
_CHANGE_RE = re.compile(r"(改成|改为|不再是|更新|定稿|拍板|纠正|变更|新增|决定|现在|以后就)")
_PROMISE_RE = re.compile(r"(约定|承诺|以后|不许|必须|记得|监督|欠|口令|口径|规矩|答应)")


def three_questions(text: str) -> dict:
    """启发式预判三问（写入时的参考答案，不是判决书）。"""
    return {
        "有爱": bool(_LOVE_RE.search(text)),
        "有变": bool(_CHANGE_RE.search(text)),
        "有约": bool(_PROMISE_RE.search(text)),
    }


def gate(text: str = "", answers: tuple[bool, bool, bool] | None = None,
         force: bool = False, quick: bool = False) -> dict:
    """三问门控。返回通过的关卡名；拦下则抛 GateRefused。

    answers = 我写入时的自答 (有爱, 有变, 有约)；缺省用启发式。
    force = 主人「记下来：X」，跳过三问。
    quick = 流水快记（2026-11-15 门控分级·第二级）：当日流水直入不问三问——
        记账不必每次搬出前额叶，底下的小胶质免疫永远全查。
    """
    if force:
        return {"force": "主人亲口说的，直接入册"}
    if quick:
        return {"quick": "流水快记直入（免疫仍全查）"}
    if answers is not None:
        verdict = {"有爱": answers[0], "有变": answers[1], "有约": answers[2]}
    else:
        verdict = three_questions(text)
    passed = [name for name, ok in verdict.items() if ok]
    if not passed:
        raise GateRefused(
            "三问皆否：这事没爱、没变、没约——小事不占脑容量，"
            "不过主人要是想记，说一声「记下来」就行。")
    return verdict


# 工作记忆窗（7±2）：刚看过的东西在手边放着，别转身就忘。
# 只装 id 不装正文——手边放目录，书还在架子上（渐进披露的哲学）。
class WorkingMemory:
    """前额叶常驻窗口：容量 7±2，满了挤掉最旧的。"""

    def __init__(self, capacity: int = 9) -> None:
        self.capacity = capacity
        self.items: list[str] = []

    def hold(self, item: str) -> None:
        if item in self.items:
            self.items.remove(item)  # 重提 = 重新驻留
        self.items.append(item)
        if len(self.items) > self.capacity:
            self.items.pop(0)  # 满了挤掉最旧的

    def window(self) -> list[str]:
        return list(self.items)


WORKING = WorkingMemory()
