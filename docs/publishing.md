# 发布到开源社区

本仓库内容已经脱敏，但**对外公开是不可逆动作**，发布前请按下面的清单在本地确认一遍。

## 0. 本地确认

```bash
cd chat-to-deliverables

python scripts/verify_delivery.py --demo
python scripts/privacy_audit.py --demo
python scripts/verify_delivery.py --manifest examples/manifest.example.json
python scripts/privacy_audit.py --root .
```

前三条应为通过，第四条应为 `命中 0 处`。若第四条有命中，先修掉再发布；命中值只显示前 4 个字符，便于把审计报告本身贴到公开场合。

如有项目专有敏感词，写本地私有词表再跑一次：

```bash
python scripts/privacy_audit.py --root . --patterns patterns.local.json
```

`patterns.local.json` 已在 `.gitignore` 中，不会入库。词表格式为每行一个词，`re:` 前缀表示正则，`#` 开头为注释。

## 1. 初始化本地仓库

```bash
git init -b main
git config user.name  "<你的公开昵称>"
git config user.email "<你的公开邮箱>"
git add .
git commit -m "feat: initial release of chat-to-deliverables"
```

说明：本仓库不预设任何身份信息，`user.name` / `user.email` 由发布者自行设置。许可里的版权归属写的是 `chat-to-deliverables contributors`，不绑定个人。

## 2A. 用 GitHub CLI 发布

```bash
gh auth login
gh repo create chat-to-deliverables --public --source=. --push
```

`gh repo create` 会创建远程仓库、设置 `origin` 并推送。若只想先创建不推送，去掉 `--push` 后手动 `git push -u origin main`。

## 2B. 用纯 git 发布到任意托管平台

在平台上手动创建一个空仓库（不要勾选初始化 README / 许可），然后：

```bash
git remote add origin <平台返回的仓库地址>
git push -u origin main
```

Gitee、CNB、Codeberg、GitLab 等平台均适用；平台地址不要写进本仓库文档。

## 3. 发布后建议

```bash
git tag -a v0.1.0 -m "v0.1.0"
git push origin v0.1.0
```

- 在平台上基于 tag 建一个 Release，正文抄 `CHANGELOG.md` 的 0.1.0 段。
- 仓库描述建议：`把一段自然语言对话，蒸馏成能验收、能复现、能交付的一整套产物`。
- 话题标签建议：`agent` / `prompt-engineering` / `workflow` / `sop` / `skill` / `deliverables`。
- 欢迎把新的失败案例与决策表条目提回来，见 `CONTRIBUTING.md`。

## 4. 公开前检查清单

- [ ] `python scripts/privacy_audit.py --root .` 输出 `命中 0 处`
- [ ] 本地私有词表不在 `git status` 里
- [ ] `git diff --cached` 里没有本地绝对路径、内部标识符或真实身份信息
- [ ] `LICENSE` 存在，且版权归属不暴露个人身份
- [ ] `README.md` 的快速开始三条命令都能跑通
- [ ] `CHANGELOG.md` 版本号与即将打的 tag 一致
- [ ] 确认仓库可见性与组织归属（个人 / 组织）后再执行 push

## 5. 关于许可

代码与文档统一 MIT。文档里引用的规范条款、产品名、工具名仅作说明用途，不构成授权或背书。若后续加入来自第三方的模板或样例，需在 `CHANGELOG.md` 与对应文件里注明来源与许可。
