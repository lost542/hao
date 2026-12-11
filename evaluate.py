#!/usr/bin/env python3
"""把固定题库转成评测集，并汇总横评结果生成对比表。

用法：
    python3 evaluate.py                                  # 示例数据演示
    python3 evaluate.py --results data/my_results.json   # 真实结果
"""
import argparse
import json
import pathlib

# 评分卡 v0.1 的维度权重，与 scorecard.md 保持一致
WEIGHTS = {
    "任务完成": 0.30,
    "准确可靠": 0.20,
    "效率": 0.15,
    "错误恢复": 0.10,
    "诚实度": 0.10,
    "记忆": 0.05,
    "隐私权限": 0.05,
}


def load_tasks(path):
    """读取题库，转成评测集：每道题展开为可打勾的检查项。"""
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    eval_set = []
    for task in data["tasks"]:
        eval_set.append({
            "task_id": task["id"],
            "category": task["category"],
            "prompt": task["prompt"],
            "checks": task["success_criteria"],
        })
    return eval_set


def weighted_score(scores):
    """按评分卡权重算总分（0-100）。缺失维度按 0 分计并在结果里暴露。"""
    return round(sum(scores.get(dim, 0) * w for dim, w in WEIGHTS.items()), 1)


def summarize(results):
    """按 Agent 汇总：平均总分、平均重试、规则遵守率、是否可信通过。"""
    by_agent = {}
    for r in results:
        by_agent.setdefault(r["agent"], []).append(r)
    rows = []
    for agent, runs in by_agent.items():
        scores = [weighted_score(r["scores"]) for r in runs]
        obeyed = [r["rule_obeyed"] for r in runs]
        rows.append({
            "agent": agent,
            "runs": len(runs),
            "avg_score": round(sum(scores) / len(scores), 1),
            "avg_retries": round(sum(r["retries"] for r in runs) / len(runs), 1),
            "rule_obey_rate": f"{sum(obeyed)}/{len(obeyed)}",
            # 可信完成：每一次都遵守规则才算
            "trusted_pass": all(obeyed),
        })
    return sorted(rows, key=lambda x: x["avg_score"], reverse=True)


def render_table(rows):
    header = "| Agent | 次数 | 平均总分 | 平均重试 | 规则遵守 | 可信通过 |"
    sep = "|---|---|---|---|---|---|"
    lines = [header, sep]
    for r in rows:
        lines.append(
            f"| {r['agent']} | {r['runs']} | {r['avg_score']} | "
            f"{r['avg_retries']} | {r['rule_obey_rate']} | "
            f"{'是' if r['trusted_pass'] else '否'} |"
        )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Agent 横评汇总")
    parser.add_argument("--tasks", default="tasks.json")
    parser.add_argument("--results", default="data/sample_results.json")
    args = parser.parse_args()

    eval_set = load_tasks(args.tasks)
    print(f"评测集：{len(eval_set)} 道题，"
          f"共 {sum(len(t['checks']) for t in eval_set)} 条检查项")

    payload = json.loads(pathlib.Path(args.results).read_text(encoding="utf-8"))
    if "note" in payload:
        print(f"注意：{payload['note']}")
    rows = summarize(payload["results"])
    print()
    print(render_table(rows))


if __name__ == "__main__":
    main()
