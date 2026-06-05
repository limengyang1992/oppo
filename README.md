# 机会雷达 · Opportunity Radar

李蒙阳的学术机会跟踪与可视化系统。

## 功能

- 每天 08:00 自动调用 LLM 扫描并更新机会数据
- 雷达图 + 时间轴可视化近6个月所有机会
- 匹配度评分与行动建议
- 网页内聊天更新档案，或通过 GitHub Issue 触发更新

## 启用步骤

1. 在仓库 **Settings → Secrets → Actions** 添加：
   - `LLM_API_KEY`：你的 LLM API Key（支持智谱 GLM / 阿里 Qwen / DeepSeek / OpenAI）

2. 在 `config.json` 配置使用的提供商和模型

3. 启用 **GitHub Pages**（Settings → Pages → 源选 main 分支根目录）

4. 打开网页，在「设置」填入 LLM API Key 和 GitHub PAT（用于网页内档案更新）

## 档案更新方式

**方式一（推荐）**：打开网页 → 档案 Tab → 直接聊天更新

**方式二（备选）**：创建 GitHub Issue → 打上 `profile-update` 标签 → 自动触发更新
