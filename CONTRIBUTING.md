# 贡献指南

## 可以贡献什么

按价值从高到低：

1. **新的失败案例**（`methodology/05-failure-cases.md`）：现象、根因、修复、沉淀规则四列。真实踩过的坑比新理论有价值。
2. **新的决策表条目**（`methodology/03-decision-table.md`）：用户信号、隐含约束、智能体动作、禁止动作。
3. **新的指令→动作配对样本**（`methodology/04-examples.md`）：保留原始口语措辞，不要润色成书面语。
4. **新的校验规则**（`scripts/verify_delivery.py`）：必须是纯函数 + 显式规则 + `--demo` 自测覆盖。
5. **新的模板**（`templates/`）：来自真实交付、可直接使用，而非想象出来的占位文本。

## 硬性要求

- **不放真实个人信息**：姓名、学号/工号、机构、时间地点、本地绝对路径、平台内部标识符、真实文献题录一律不进仓库。提交前跑：
  ```bash
  python scripts/privacy_audit.py --root .
  ```
- **不放未经核实的事实数据**：编号、页码、指标数值、出处链接必须可回源核对，或明确标注为虚构示例。
- **不放具体领域绑定**：新增内容要能迁移到别的题目；领域常量写成「示例参数」并说明可替换。
- **脚本零第三方依赖**：只用 Python 标准库，且 `python scripts/<name>.py --demo` 必须通过。
- **不用截图描述版式**：用坐标、尺寸、结构断言表达。

## 提交前自检

```bash
python scripts/verify_delivery.py --demo
python scripts/privacy_audit.py --demo
python scripts/privacy_audit.py --root .
```

三个命令全绿再提 PR。PR 描述里写清楚：新增的是哪类能力、来自什么真实场景（可脱敏描述）、迁移到别的场景时哪些参数需要替换。

## 许可

贡献即视为同意以 MIT 许可发布。不要在贡献内容里嵌入与 MIT 冲突的授权声明。
