#!/usr/bin/env python3
"""
完整的SWE-smith数据生成流程 - 一键式自动化
实现两种测试生成方案，并对齐SWE-bench格式

使用方法：
python build_complete_dataset.py --repo tkrajina__gpxpy.09fc46b3 --num_bugs 5
"""
import argparse
import json
import os
import sys
import subprocess
from pathlib import Path
from datetime import datetime
import random

import swesmith.windows_compat

LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR_BUG_GEN = LOG_DIR / "bug_gen"
LOG_DIR_RUN_VALIDATION = LOG_DIR / "run_validation"
LOG_DIR_TASKS = LOG_DIR / "task_insts"
LOG_DIR_IMAGES = LOG_DIR / "build_images"


def check_docker_available():
    """
    检查 Docker 是否可用
    """
    try:
        result = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False


def main(
    repo: str,
    num_bugs: int = 5,
    bug_type: str = "all",
    workers: int = 4,
    model: str = None,
    config_file: str = "configs/bug_gen/class_basic.yml",
    use_scheme_a: bool = True,
    use_scheme_b: bool = False,
    skip_bug_gen: bool = False,
    skip_collect: bool = False,
    skip_valid: bool = False,
    skip_gather: bool = False,
    skip_issue_gen: bool = False,
    skip_docker: bool = False,
):
    """
    完整的数据生成流程 - 完全自动化
    """
    print("=" * 80)
    print("SWE-smith 完整数据集生成流程 - 一键自动化")
    print("=" * 80)
    print(f"仓库: {repo}")
    print(f"目标bug数量: {num_bugs}")
    print(f"Bug类型: {bug_type}")
    print(f"工作进程数: {workers}")
    print(f"模型: {model or 'gpt-5.3-codex (环境变量)'}")
    schemes = []
    if use_scheme_a:
        schemes.append("A (原仓库测试)")
    if use_scheme_b:
        schemes.append("B (LLM生成)")
    print(f"测试生成方案: {', '.join(schemes) if schemes else '无'}")
    print(f"时间: {datetime.now()}")
    print("=" * 80)

    if not skip_docker:
        print("\n[步骤0] 检查Docker环境...")
        if check_docker_available():
            print("OK: Docker 可用")
        else:
            print("WARNING: Docker 不可用，将使用方案B (LLM生成测试)")
            use_scheme_a = False
            use_scheme_b = True
    else:
        print("\n[步骤0] 跳过Docker检查")

    bug_gen_path = LOG_DIR_BUG_GEN / repo

    if bug_gen_path.exists() and not skip_bug_gen:
        print(f"\nWARNING: 检测到已存在的bug生成目录: {bug_gen_path}")
        print("  跳过bug生成步骤...")
        skip_bug_gen = True

    if not skip_bug_gen:
        print("\n[步骤1] 运行bug生成...")
        print(f"配置文件: {config_file}")
        print(f"目标bug数量: {num_bugs}")

        from swesmith.bug_gen.llm.modify import main as bug_gen_main

        try:
            bug_gen_main(
                repo=repo,
                config_file=config_file,
                n_bugs=1,
                model=model,
                n_workers=workers,
                max_bugs=num_bugs
            )
            print("OK: Bug生成完成")
        except Exception as e:
            print(f"ERROR: Bug生成失败: {e}")
            return 1

    if not (LOG_DIR_BUG_GEN / repo).exists():
        print(f"\nERROR: Bug生成目录不存在: {LOG_DIR_BUG_GEN / repo}")
        return 1

    if not skip_collect:
        print("\n[步骤2] 收集patches...")

        from swesmith.bug_gen.collect_patches import main as collect_patches_main

        try:
            collect_patches_main(
                bug_gen_path=str(LOG_DIR_BUG_GEN / repo),
                bug_type=bug_type,
                num_bugs=num_bugs
            )
            print("OK: Patches收集完成")
        except Exception as e:
            print(f"ERROR: Patches收集失败: {e}")
            return 1

    patches_file = LOG_DIR_BUG_GEN / f"{repo}_{bug_type}_patches.json"
    if num_bugs != -1 and num_bugs > 0:
        patches_file = patches_file.with_name(
            patches_file.stem + f"_n{num_bugs}" + patches_file.suffix
        )

    if not patches_file.exists():
        print(f"\nERROR: patches文件不存在: {patches_file}")
        return 1

    print(f"OK: Patches文件: {patches_file}")

    validation_logs_path = LOG_DIR_RUN_VALIDATION / repo

    if use_scheme_a and not skip_valid:
        print("\n[步骤3] 运行验证（方案A：运行原仓库测试）...")

        if not check_docker_available():
            print("WARNING: Docker不可用，跳过方案A验证")
            use_scheme_a = False
            use_scheme_b = True
        else:
            print("方案A会:")
            print("1. 在原仓库上运行测试（pre-gold）")
            print("2. 应用bug补丁")
            print("3. 再次运行测试（post-gold）")
            print("4. 比较两次测试结果，生成FAIL_TO_PASS和PASS_TO_PASS")

            from swesmith.harness.valid import main as valid_main

            try:
                valid_main(
                    bug_patches=str(patches_file),
                    workers=workers,
                    redo_existing=False
                )
                print("OK: 方案A验证完成")
            except Exception as e:
                print(f"ERROR: 方案A验证失败: {e}")
                use_scheme_a = False
                use_scheme_b = True

    if use_scheme_b:
        print("\n[步骤3b] 使用方案B（LLM生成测试）...")

        try:
            from generate_tests_with_llm import main as llm_gen_main
            from swesmith.constants import FAIL_TO_PASS, PASS_TO_PASS

            print("正在使用LLM为每个bug生成测试用例...")

            llm_gen_main(
                bug_gen_path=str(LOG_DIR_BUG_GEN / repo),
                num_bugs=num_bugs,
                model=model or os.getenv("DEFAULT_MODEL", "gpt-5.3-codex")
            )

            print("OK: LLM测试生成完成")

        except ImportError as ie:
            print(f"WARNING: generate_tests_with_llm 模块不可用: {ie}")
        except Exception as e:
            print(f"ERROR: LLM测试生成失败: {e}")

    if not skip_gather:
        print("\n[步骤4] 收集并构建SWE-bench格式数据集...")

        if check_docker_available():
            from swesmith.harness.gather import main as gather_main

            try:
                gather_main(
                    validation_logs_path=str(validation_logs_path),
                    debug_subprocess=False,
                    override_branch=False,
                    repush_image=False,
                    verbose=True
                )
                print("OK: 数据集收集完成")
            except Exception as e:
                print(f"WARNING: 数据集收集失败: {e}")
                print("  将尝试手动构建任务文件...")
                create_manual_tasks(patches_file, repo)
        else:
            print("WARNING: Docker不可用，尝试手动构建任务文件...")
            create_manual_tasks(patches_file, repo)

    tasks_file = LOG_DIR_TASKS / f"{repo}.json"

    if tasks_file.exists():
        print(f"\nOK: 任务文件已生成: {tasks_file}")
        with open(tasks_file, 'r') as f:
            tasks = json.load(f)
        print(f"包含 {len(tasks)} 个任务实例")

        print("\n前3个实例的格式:")
        for i, task in enumerate(tasks[:3]):
            print(f"\n实例 {i+1}:")
            for key in ["instance_id", "repo", "patch", "FAIL_TO_PASS", "PASS_TO_PASS"]:
                if key in task:
                    if key in ["FAIL_TO_PASS", "PASS_TO_PASS"]:
                        val = task[key]
                        if isinstance(val, list):
                            print(f"  {key}: {len(val)} 个测试")
                        elif isinstance(val, dict):
                            print(f"  {key}: {len(val)} 个测试")
                    elif key == "patch":
                        print(f"  {key}: ... ({len(task[key])} 字符)")
                    else:
                        print(f"  {key}: {task[key]}")

    if not skip_issue_gen and tasks_file.exists():
        print("\n[步骤5] 生成问题描述（problem_statement）...")

        if check_docker_available():
            try:
                from swesmith.issue_gen.generate import IssueGen

                print("使用IssueGen生成问题描述...")
                ig = IssueGen(
                    dataset_path=str(tasks_file),
                    config_file="configs/issue_gen/ig_v2.yaml",
                    workers=workers,
                    redo_existing=False
                )
                ig.run()
                print("OK: 问题描述生成完成")
            except Exception as e:
                print(f"WARNING: IssueGen失败: {e}")
                print("  尝试使用get_static.py...")

                try:
                    from swesmith.issue_gen.get_static import main as get_static_main
                    get_static_main(tasks_file)
                    print("OK: 静态问题描述生成完成")
                except Exception as e2:
                    print(f"ERROR: 静态问题描述生成也失败: {e2}")
        else:
            print("WARNING: Docker不可用，跳过问题描述生成")

    print("\n" + "=" * 80)
    print("完整流程完成！")
    print("=" * 80)
    print("\n生成的文件:")
    print(f"- Patches文件: {patches_file}")
    print(f"- Bug生成日志: {bug_gen_path}/")
    if validation_logs_path.exists():
        print(f"- 验证日志: {validation_logs_path}/")
    if tasks_file.exists():
        print(f"- 任务文件: {tasks_file}")
    print("\n下一步:")
    print(f"1. 查看任务文件: Get-Content {tasks_file} | ConvertFrom-Json | Select -First 3")
    print(f"2. 验证任务格式: python align_swebench_format.py {tasks_file}")

    return 0


def create_manual_tasks(patches_file: Path, repo: str):
    """手动从patches创建任务文件"""
    from swesmith.constants import KEY_INSTANCE_ID, KEY_PATCH, FAIL_TO_PASS, PASS_TO_PASS

    try:
        with open(patches_file, 'r') as f:
            patches = json.load(f)

        tasks = []
        for patch in patches:
            task = {
                KEY_INSTANCE_ID: patch.get(KEY_INSTANCE_ID, "unknown"),
                "repo": repo,
                KEY_PATCH: patch.get(KEY_PATCH, ""),
                FAIL_TO_PASS: patch.get(FAIL_TO_PASS, []),
                PASS_TO_PASS: patch.get(PASS_TO_PASS, []),
                "version": "1.0.0",
                "problem_statement": patch.get("problem_statement", "Bug in code that needs fixing."),
            }
            if "explanation" in patch:
                task["explanation"] = patch["explanation"]
            tasks.append(task)

        tasks_file = LOG_DIR_TASKS / f"{repo}.json"
        tasks_file.parent.mkdir(parents=True, exist_ok=True)
        with open(tasks_file, 'w') as f:
            json.dump(tasks, f, indent=2)
        print(f"OK: 任务文件已创建: {tasks_file}")
    except Exception as e:
        print(f"ERROR: 手动创建任务文件失败: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="完整的SWE-smith数据生成流程 - 一键自动化"
    )
    parser.add_argument(
        "--repo",
        required=True,
        type=str,
        help="仓库名称，如 tkrajina__gpxpy.09fc46b3"
    )
    parser.add_argument(
        "-n", "--num_bugs",
        type=int,
        default=5,
        help="生成的bug数量（默认5）"
    )
    parser.add_argument(
        "--type",
        dest="bug_type",
        type=str,
        default="all",
        help="bug类型（默认all）"
    )
    parser.add_argument(
        "-w", "--workers",
        type=int,
        default=4,
        help="并行工作进程数（默认4）"
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="使用的模型（默认使用环境变量）"
    )
    parser.add_argument(
        "-c", "--config_file",
        type=str,
        default="configs/bug_gen/class_basic.yml",
        help="bug生成配置文件（默认configs/bug_gen/class_basic.yml）"
    )
    parser.add_argument(
        "--scheme_a",
        dest="use_scheme_a",
        action="store_true",
        default=True,
        help="使用方案A：原仓库测试（默认启用）"
    )
    parser.add_argument(
        "--no_scheme_a",
        dest="use_scheme_a",
        action="store_false",
        help="禁用方案A"
    )
    parser.add_argument(
        "--scheme_b",
        dest="use_scheme_b",
        action="store_true",
        default=False,
        help="使用方案B：LLM生成测试"
    )
    parser.add_argument(
        "--skip_bug_gen",
        action="store_true",
        help="跳过bug生成步骤"
    )
    parser.add_argument(
        "--skip_collect",
        action="store_true",
        help="跳过patches收集步骤"
    )
    parser.add_argument(
        "--skip_valid",
        action="store_true",
        help="跳过验证步骤"
    )
    parser.add_argument(
        "--skip_gather",
        action="store_true",
        help="跳过数据集收集步骤"
    )
    parser.add_argument(
        "--skip_issue_gen",
        action="store_true",
        help="跳过问题描述生成步骤"
    )
    parser.add_argument(
        "--skip_docker",
        action="store_true",
        help="跳过Docker检查"
    )

    args = parser.parse_args()
    sys.exit(main(**vars(args)))
