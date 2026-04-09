#!/usr/bin/env python3
"""
方案B：使用LLM生成测试用例
当原仓库没有适用的测试时，调用LLM生成FAIL_TO_PASS和PASS_TO_PASS字段
"""
import argparse
import json
import os
from pathlib import Path
from dotenv import load_dotenv
import litellm

# 加载环境变量
load_dotenv()


PROMPT_GENERATE_TESTS = """你是一个专业的软件测试工程师。请为以下代码中的bug生成测试用例。

原始代码（正确版本）：
```python
{correct_code}
```

有bug的代码：
```python
{buggy_code}
```

请生成以下类型的测试用例：
1. FAIL_TO_PASS测试（至少3个）：在有bug时失败，修复后应该通过的测试
2. PASS_TO_PASS测试（至少2个）：无论是否有bug都应该通过的测试

请以JSON格式返回，格式如下：
{{
    "FAIL_TO_PASS": [
        "test_name_1",
        "test_name_2",
        "test_name_3"
    ],
    "PASS_TO_PASS": [
        "test_name_a",
        "test_name_b"
    ],
    "test_codes": {{
        "test_name_1": "完整的测试代码...",
        "test_name_2": "完整的测试代码...",
        ...
    }}
}}

注意：
- FAIL_TO_PASS测试应该能够检测出bug
- PASS_TO_PASS测试应该检查与bug无关的功能
- 测试用例应该是可执行的Python代码
- 使用unittest或pytest格式都可以
"""


def generate_tests_with_llm(
    correct_code: str,
    buggy_code: str,
    model: str = None
) -&gt; dict:
    """
    使用LLM生成测试用例

    Args:
        correct_code: 正确的代码
        buggy_code: 有bug的代码
        model: 使用的模型，默认使用环境变量

    Returns:
        包含FAIL_TO_PASS和PASS_TO_PASS的字典
    """
    if model is None:
        model = os.getenv("DEFAULT_MODEL", "gpt-5.3-codex")

    prompt = PROMPT_GENERATE_TESTS.format(
        correct_code=correct_code,
        buggy_code=buggy_code
    )

    print(f"调用LLM生成测试用例，模型: {model}")

    try:
        response = litellm.completion(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=2000
        )

        content = response.choices[0].message.content.strip()

        # 尝试提取JSON
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]

        result = json.loads(content.strip())

        print("✓ 测试用例生成成功!")
        print(f"  FAIL_TO_PASS: {len(result.get('FAIL_TO_PASS', []))} 个")
        print(f"  PASS_TO_PASS: {len(result.get('PASS_TO_PASS', []))} 个")

        return result

    except Exception as e:
        print(f"✗ 测试用例生成失败: {e}")
        return {
            "FAIL_TO_PASS": [],
            "PASS_TO_PASS": [],
            "test_codes": {}
        }


def process_metadata_file(
    metadata_path: str | Path,
    model: str = None
) -&gt; dict:
    """
    处理单个metadata文件，添加LLM生成的测试用例

    Args:
        metadata_path: metadata JSON文件路径
        model: 使用的模型

    Returns:
        更新后的metadata
    """
    metadata_path = Path(metadata_path)

    with open(metadata_path, 'r') as f:
        metadata = json.load(f)

    correct_code = metadata.get("rewrite", "")
    buggy_code = metadata.get("output", "")

    if not correct_code or not buggy_code:
        print(f"警告: metadata文件缺少代码: {metadata_path}")
        return metadata

    # 移除代码块标记
    if buggy_code.startswith("```python"):
        buggy_code = buggy_code[9:]
    if buggy_code.startswith("```"):
        buggy_code = buggy_code[3:]
    if buggy_code.endswith("```"):
        buggy_code = buggy_code[:-3]

    # 生成测试用例
    tests = generate_tests_with_llm(
        correct_code=correct_code,
        buggy_code=buggy_code,
        model=model
    )

    # 添加到metadata
    metadata["FAIL_TO_PASS"] = tests.get("FAIL_TO_PASS", [])
    metadata["PASS_TO_PASS"] = tests.get("PASS_TO_PASS", [])
    metadata["test_codes"] = tests.get("test_codes", {})
    metadata["test_generation_strategy"] = "llm"

    # 保存更新后的metadata
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)

    print(f"已更新: {metadata_path}")

    return metadata


def main(
    bug_gen_path: str | Path,
    num_bugs: int = -1,
    model: str = None
):
    """
    批量处理bug_gen目录中的metadata文件

    Args:
        bug_gen_path: bug_gen目录路径
        num_bugs: 处理的bug数量，-1表示全部
        model: 使用的模型
    """
    bug_gen_path = Path(bug_gen_path)

    if not bug_gen_path.exists():
        print(f"错误: 目录不存在: {bug_gen_path}")
        return 1

    print("=" * 80)
    print("方案B：使用LLM生成测试用例")
    print("=" * 80)
    print(f"目录: {bug_gen_path}")
    print(f"目标数量: {num_bugs if num_bugs != -1 else '全部'}")
    print("=" * 80)

    # 查找所有metadata文件
    metadata_files = []
    for root, _, files in os.walk(bug_gen_path):
        for file in files:
            if file.startswith("metadata__") and file.endswith(".json"):
                metadata_files.append(Path(root) / file)

    print(f"找到 {len(metadata_files)} 个metadata文件")

    if num_bugs != -1:
        metadata_files = metadata_files[:num_bugs]
        print(f"将处理前 {num_bugs} 个")

    # 处理每个文件
    processed = 0
    for metadata_file in metadata_files:
        print(f"\n[{processed+1}/{len(metadata_files)}] 处理: {metadata_file}")
        process_metadata_file(metadata_file, model=model)
        processed += 1

    print("\n" + "=" * 80)
    print(f"处理完成! 共处理 {processed} 个文件")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="方案B：使用LLM生成测试用例"
    )
    parser.add_argument(
        "bug_gen_path",
        type=str,
        help="bug_gen目录路径，如 logs/bug_gen/tkrajina__gpxpy.09fc46b3"
    )
    parser.add_argument(
        "-n",
        "--num_bugs",
        type=int,
        default=-1,
        help="处理的bug数量（-1表示全部）"
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="使用的模型（默认使用环境变量）"
    )

    args = parser.parse_args()
    main(**vars(args))
