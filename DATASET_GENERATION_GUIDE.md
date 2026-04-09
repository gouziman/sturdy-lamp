# SWE-smith 完整数据集生成指南

本指南详细说明如何使用SWE-smith生成与SWE-bench格式完全对齐的数据集，包括两种测试生成方案。

## 目录

1. [SWE-bench数据格式](#swe-bench数据格式)
2. [两种测试生成方案](#两种测试生成方案)
3. [完整使用流程](#完整使用流程)
4. [脚本说明](#脚本说明)
5. [快速开始](#快速开始)

---

## SWE-bench数据格式

根据官方文档，SWE-bench的完整数据格式如下：

```json
{
  "instance_id": "owner__repo-pr_number",
  "repo": "owner/repo",
  "issue_id": 123,
  "base_commit": "commit_hash",
  "problem_statement": "Issue description...",
  "version": "Repository package version",
  "issue_url": "GitHub issue URL",
  "pr_url": "GitHub pull request URL",
  "patch": "Gold solution patch",
  "test_patch": "Test patch",
  "created_at": "Date of creation",
  "FAIL_TO_PASS": ["test1", "test2", ...],
  "PASS_TO_PASS": ["testA", "testB", ...]
}
```

### 关键字段说明

- **instance_id**: 唯一实例标识符
- **repo**: 仓库名称
- **patch**: 修复补丁（gold patch）
- **problem_statement**: 问题描述（这是SWE-bench的核心）
- **FAIL_TO_PASS**: 原仓库通过但注入bug后不通过的测试
- **PASS_TO_PASS**: 原仓库和注入bug后都通过的测试

---

## 两种测试生成方案

### 方案A：运行原仓库的测试（推荐）

**适用场景**：原仓库有完整的测试套件

**工作原理**：
1. 在原仓库上运行所有测试（pre-gold）
2. 应用bug补丁
3. 再次运行所有测试（post-gold）
4. 比较两次测试结果：
   - **FAIL_TO_PASS**: pre-gold通过，post-gold失败
   - **PASS_TO_PASS**: pre-gold和post-gold都通过

**优点**：
- 使用真实的测试用例，质量高
- 符合SWE-bench的原始设计
- 测试结果可靠

### 方案B：使用LLM生成测试用例

**适用场景**：原仓库没有测试，或测试不适合

**工作原理**：
1. 分析正确代码和有bug的代码
2. 使用LLM生成：
   - FAIL_TO_PASS测试：检测bug的测试
   - PASS_TO_PASS测试：与bug无关的功能测试

**优点**：
- 不依赖原仓库的测试
- 灵活可控
- 可以生成针对性测试

---

## 完整使用流程

### 流程图

```
1. 配置环境变量
   ↓
2. 运行bug_gen（生成bug）
   ↓
3. 运行collect_patches（收集patches）
   ↓
4. 选择测试生成方案：
   ├─ 方案A → 运行valid（运行原仓库测试）
   └─ 方案B → 运行generate_tests_with_llm（LLM生成测试）
   ↓
5. 运行gather（收集验证结果）
   ↓
6. 运行issue_gen（生成problem_statement）
   ↓
7. 运行align_swebench_format（对齐SWE-bench格式）
```

---

## 脚本说明

### 1. build_complete_dataset.py

完整流程的入口脚本，整合所有步骤。

**使用方法**：

```bash
# 完整流程
python build_complete_dataset.py --repo tkrajina__gpxpy.09fc46b3 --num_bugs 5 --workers 4

# 跳过某些步骤
python build_complete_dataset.py --repo tkrajina__gpxpy.09fc46b3 --skip_bug_gen --skip_collect
```

**参数说明**：
- `--repo`: 仓库名称（必需）
- `--num_bugs`: 生成的bug数量，-1表示全部
- `--type`: bug类型，默认all
- `--workers`: 并行工作进程数，默认4
- `--model`: 使用的模型
- `--skip_*`: 跳过相应步骤

### 2. generate_tests_with_llm.py

方案B：使用LLM生成测试用例。

**使用方法**：

```bash
# 处理所有metadata文件
python generate_tests_with_llm.py logs/bug_gen/tkrajina__gpxpy.09fc46b3

# 处理指定数量
python generate_tests_with_llm.py logs/bug_gen/tkrajina__gpxpy.09fc46b3 --num_bugs 5 --model gpt-5.3-codex
```

**参数说明**：
- `bug_gen_path`: bug_gen目录路径（必需）
- `--num_bugs`: 处理的bug数量，-1表示全部
- `--model`: 使用的模型

### 3. align_swebench_format.py

对齐SWE-bench数据格式的脚本。

**使用方法**：

```bash
# 基本使用
python align_swebench_format.py logs/tasks/tkrajina__gpxpy.09fc46b3.json

# 完整参数
python align_swebench_format.py \
  logs/tasks/tkrajina__gpxpy.09fc46b3.json \
  --repo_name tkrajina/gpxpy \
  --base_commit 09fc46b3... \
  --version 1.5.0 \
  --overwrite
```

**参数说明**：
- `input_path`: 输入JSON文件路径（必需）
- `--output_path`: 输出JSON文件路径
- `--repo_name`: 仓库名称
- `--base_commit`: 基础提交哈希
- `--version`: 版本号
- `--overwrite`: 覆盖输出文件

---

## 快速开始

### 准备工作

1. 配置环境变量（.env文件）：
```env
GITHUB_TOKEN=your_github_token
OPENAI_API_KEY=your_openai_key
OPENAI_API_BASE=https://your-proxy.com/v1
DEFAULT_MODEL=gpt-5.3-codex
```

2. 确保已构建基础镜像：
```bash
docker images | grep swesmith-dind
```

### 方案A：使用原仓库测试（推荐）

```bash
# 步骤1: 生成bug
python -m swesmith.bug_gen.llm.modify \
  --n_bugs 5 \
  --config_file configs/bug_gen/class_basic.yml \
  --model gpt-5.3-codex \
  tkrajina__gpxpy.09fc46b3

# 步骤2: 收集patches
python -m swesmith.bug_gen.collect_patches \
  logs/bug_gen/tkrajina__gpxpy.09fc46b3 \
  --num_bugs 5

# 步骤3: 运行验证（方案A）
python -m swesmith.harness.valid \
  logs/bug_gen/tkrajina__gpxpy.09fc46b3_all_patches_n5.json \
  --workers 4

# 步骤4: 收集验证结果
python -m swesmith.harness.gather \
  logs/run_validation/tkrajina__gpxpy.09fc46b3 \
  --verbose

# 步骤5: 生成问题描述
python -m swesmith.issue_gen.generate \
  --config_file configs/issue_gen/ig_v2.yaml \
  --workers 1

# 步骤6: 对齐SWE-bench格式
python align_swebench_format.py \
  logs/tasks/tkrajina__gpxpy.09fc46b3.json
```

### 方案B：使用LLM生成测试

```bash
# 步骤1: 生成bug
python -m swesmith.bug_gen.llm.modify \
  --n_bugs 5 \
  --config_file configs/bug_gen/class_basic.yml \
  --model gpt-5.3-codex \
  tkrajina__gpxpy.09fc46b3

# 步骤2: 使用LLM生成测试用例（方案B）
python generate_tests_with_llm.py \
  logs/bug_gen/tkrajina__gpxpy.09fc46b3 \
  --num_bugs 5 \
  --model gpt-5.3-codex

# 步骤3: 收集patches
python -m swesmith.bug_gen.collect_patches \
  logs/bug_gen/tkrajina__gpxpy.09fc46b3 \
  --num_bugs 5

# 步骤4: 对齐SWE-bench格式
python align_swebench_format.py \
  logs/bug_gen/tkrajina__gpxpy.09fc46b3_all_patches_n5.json \
  --repo_name tkrajina/gpxpy
```

### 使用一站式脚本

```bash
# 完整流程（会引导你完成每一步）
python build_complete_dataset.py \
  --repo tkrajina__gpxpy.09fc46b3 \
  --num_bugs 5 \
  --workers 4 \
  --model gpt-5.3-codex
```

---

## 输出文件说明

### 生成的文件

1. **bug_gen日志**: `logs/bug_gen/{repo}/`
   - metadata文件: `metadata__*.json`
   - diff文件: `bug__*.diff`

2. **patches文件**: `logs/bug_gen/{repo}_*_patches.json`
   - 收集的所有bug补丁

3. **验证日志**: `logs/run_validation/{repo}/`
   - 包含pre-gold和post-gold测试结果

4. **任务文件**: `logs/tasks/{repo}.json`
   - SWE-bench格式的任务实例

5. **对齐后的文件**: `logs/tasks/{repo}_swebench.json`
   - 完全对齐SWE-bench格式的最终文件

---

## 常见问题

### Q: 如何选择方案A还是方案B？

**A**: 
- 如果原仓库有完善的测试套件，使用**方案A**
- 如果原仓库没有测试，使用**方案B**
- 可以结合使用两种方案

### Q: 验证步骤超时怎么办？

**A**: 
1. 增加timeout时间（修改配置文件）
2. 减少并行工作进程数
3. 使用更小的仓库

### Q: 生成的problem_statement为空怎么办？

**A**:
1. 确保已运行issue_gen步骤
2. 检查configs/issue_gen/下的配置文件
3. 或使用get_static.py生成静态问题描述

### Q: 如何验证生成的数据集是否正确？

**A**:
1. 检查对齐后的JSON文件
2. 确保所有必需字段都存在
3. 运行align_swebench_format.py时会自动验证

---

## 参考资料

- [SWE-bench官方文档](https://www.swebench.com/)
- [SWE-bench数据集指南](https://www.swebench.com/SWE-bench/guides/datasets/)
- [SWE-bench论文](https://arxiv.org/abs/2310.06770)
- [SWE-smith GitHub仓库](https://github.com/SWE-bench/SWE-smith)
