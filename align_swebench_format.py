#!/usr/bin/env python3
"""
对齐SWE-bench数据格式
确保生成的数据包含所有必要的字段
"""
import argparse
import json
import os
from pathlib import Path
from datetime import datetime
import random
import sys

sys.path.insert(0, str(Path(__file__).parent))
import swesmith.windows_compat

from swesmith.constants import (
    PASS_TO_PASS,
    FAIL_TO_PASS,
    KEY_INSTANCE_ID,
)

SWE_BENCH_REQUIRED_FIELDS = [
    "instance_id",
    "repo",
    "base_commit",
    "problem_statement",
    "version",
    "issue_url",
    "pr_url",
    "patch",
    "test_patch",
    "created_at",
    "FAIL_TO_PASS",
    "PASS_TO_PASS",
]

SWE_BENCH_OPTIONAL_FIELDS = [
    "issue_id",
    "environment_setup_commit",
    "hints_text",
]


def align_to_swebench_format(
    task_instances: list[dict],
    repo_name: str = None,
    base_commit: str = "unknown",
    version: str = "unknown"
) -> list[dict]:
    """
    将任务实例对齐到SWE-bench格式

    Args:
        task_instances: 原始任务实例列表
        repo_name: 仓库名称（如果不包含在实例中）
        base_commit: 基础提交哈希
        version: 版本号

    Returns:
        对齐后的SWE-bench格式实例列表
    """
    aligned_instances = []

    for i, instance in enumerate(task_instances):
        aligned = {}

        aligned["instance_id"] = instance.get(KEY_INSTANCE_ID, f"{repo_name}.{i}")

        if "repo" in instance:
            aligned["repo"] = instance["repo"]
        elif repo_name:
            aligned["repo"] = repo_name
        else:
            inst_id = aligned["instance_id"]
            if "." in inst_id:
                aligned["repo"] = ".".join(inst_id.split(".")[:-1])
            else:
                aligned["repo"] = "unknown/repo"

        aligned["base_commit"] = instance.get("base_commit", base_commit)
        aligned["problem_statement"] = instance.get("problem_statement", "")
        aligned["version"] = instance.get("version", version)
        aligned["issue_url"] = instance.get("issue_url", "")
        aligned["pr_url"] = instance.get("pr_url", "")
        aligned["patch"] = instance.get("patch", "")
        aligned["test_patch"] = instance.get("test_patch", "")
        aligned["created_at"] = instance.get("created_at", datetime.now().isoformat())

        aligned["FAIL_TO_PASS"] = instance.get(FAIL_TO_PASS, [])
        aligned["PASS_TO_PASS"] = instance.get(PASS_TO_PASS, [])

        for field in SWE_BENCH_OPTIONAL_FIELDS:
            if field in instance:
                aligned[field] = instance[field]

        if not aligned["FAIL_TO_PASS"]:
            print(f"警告: 实例 {aligned['instance_id']} 的FAIL_TO_PASS为空")
        if not aligned["PASS_TO_PASS"]:
            print(f"警告: 实例 {aligned['instance_id']} 的PASS_TO_PASS为空")

        if not aligned["problem_statement"]:
            print(f"警告: 实例 {aligned['instance_id']} 的problem_statement为空")
            aligned["problem_statement"] = "There is a bug in this codebase. Please look into it and resolve the issue."

        aligned_instances.append(aligned)

    return aligned_instances


def main(
    input_path: str | Path,
    output_path: str | Path = None,
    repo_name: str = None,
    base_commit: str = "unknown",
    version: str = "unknown",
    overwrite: bool = False
):
    input_path = Path(input_path)

    if not input_path.exists():
        print(f"错误: 输入文件不存在: {input_path}")
        return 1

    with open(input_path, 'r') as f:
        task_instances = json.load(f)

    print(f"读取了 {len(task_instances)} 个任务实例")

    aligned_instances = align_to_swebench_format(
        task_instances,
        repo_name=repo_name,
        base_commit=base_commit,
        version=version
    )

    if output_path is None:
        output_path = input_path.parent / f"{input_path.stem}_swebench.json"
    else:
        output_path = Path(output_path)

    if output_path.exists() and not overwrite:
        print(f"错误: 输出文件已存在: {output_path}")
        print("使用 --overwrite 参数覆盖")
        return 1

    with open(output_path, 'w') as f:
        json.dump(aligned_instances, f, indent=2)

    print(f"\n已保存对齐后的SWE-bench格式文件: {output_path}")
    print(f"包含 {len(aligned_instances)} 个实例")

    print("\n=== 格式验证 ===")
    for field in SWE_BENCH_REQUIRED_FIELDS:
        has_field = all(field in inst for inst in aligned_instances)
        status = "✓" if has_field else "✗"
        print(f"{status} {field}")

    print("\n=== 前3个实例示例 ===")
    for i, inst in enumerate(aligned_instances[:3]):
        print(f"\n实例 {i+1}:")
        print(f"  instance_id: {inst['instance_id']}")
        print(f"  repo: {inst['repo']}")
        print(f"  FAIL_TO_PASS: {len(inst['FAIL_TO_PASS'])} 个测试")
        print(f"  PASS_TO_PASS: {len(inst['PASS_TO_PASS'])} 个测试")
        print(f"  problem_statement: {inst['problem_statement'][:50]}...")

    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="对齐SWE-bench数据格式"
    )
    parser.add_argument(
        "input_path",
        type=str,
        help="输入JSON文件路径"
    )
    parser.add_argument(
        "-o",
        "--output_path",
        type=str,
        default=None,
        help="输出JSON文件路径（默认在原文件名后添加_swebench）"
    )
    parser.add_argument(
        "--repo_name",
        type=str,
        default=None,
        help="仓库名称（如果不包含在实例中）"
    )
    parser.add_argument(
        "--base_commit",
        type=str,
        default="unknown",
        help="基础提交哈希（默认unknown）"
    )
    parser.add_argument(
        "--version",
        type=str,
        default="unknown",
        help="版本号（默认unknown）"
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="覆盖输出文件"
    )

    args = parser.parse_args()
    main(**vars(args))
