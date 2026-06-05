"""
通过 GitHub Issue 更新用户档案
触发条件：Issue 被打上 profile-update 标签
"""
import json
import os
import sys
from openai import OpenAI
from datetime import datetime, timezone, timedelta

REPO_ROOT = os.path.join(os.path.dirname(__file__), "../..")

SYSTEM_PROMPT = """你是李蒙阳的学术档案管理助手。你的任务是根据用户提供的新信息，更新他的学术档案JSON。

更新规则：
1. 新发表的论文：添加到 papers.key_venues，更新 ccf_a_for_application（如果符合"近两年+已发表可检索"的条件）
2. 新申报的项目：添加到 applied_projects
3. 职称变化：更新 title
4. 新专利：更新 patents
5. 其他信息：酌情更新对应字段
6. 始终更新 last_updated 为今天日期

输出要求：
- 只输出更新后的完整 profile.json 内容（合法JSON，无其他文字）
- 不要删除任何已有信息，只做新增或修改
"""


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_llm_client(config):
    provider = config["provider"]
    base_url = config["providers"][provider]["base_url"]
    return OpenAI(
        api_key=os.environ["LLM_API_KEY"],
        base_url=base_url,
    )


def update_profile(current_profile, issue_body, config):
    today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")

    user_prompt = f"""今天是 {today}。

当前档案：
{json.dumps(current_profile, ensure_ascii=False, indent=2)}

用户通过Issue提交的更新信息：
{issue_body}

请根据上述信息更新档案，输出完整的更新后 profile.json（纯JSON，无其他内容）：
"""

    client = get_llm_client(config)
    model = config["model"]

    print(f"[update_profile] 使用 {config['provider']} / {model} 处理档案更新...")

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.1,
        max_tokens=4000,
    )

    content = response.choices[0].message.content.strip()

    if "```json" in content:
        content = content.split("```json")[1].split("```")[0].strip()
    elif "```" in content:
        content = content.split("```")[1].split("```")[0].strip()

    updated = json.loads(content)
    return updated


def post_issue_comment(issue_number, comment):
    """通过 gh CLI 回复 issue（GitHub Actions 环境下可用）"""
    import subprocess
    repo = os.environ.get("GITHUB_REPOSITORY", "limengyang1992/oppo")
    cmd = ["gh", "issue", "comment", str(issue_number), "--body", comment, "--repo", repo]
    try:
        subprocess.run(cmd, check=True)
    except Exception as e:
        print(f"[warn] 回复 issue 失败：{e}")


def close_issue(issue_number):
    import subprocess
    repo = os.environ.get("GITHUB_REPOSITORY", "limengyang1992/oppo")
    cmd = ["gh", "issue", "close", str(issue_number), "--repo", repo]
    try:
        subprocess.run(cmd, check=True)
    except Exception as e:
        print(f"[warn] 关闭 issue 失败：{e}")


def main():
    issue_body = os.environ.get("ISSUE_BODY", "")
    issue_number = os.environ.get("ISSUE_NUMBER", "0")

    if not issue_body.strip():
        print("[error] ISSUE_BODY 为空，跳过")
        sys.exit(0)

    profile_path = os.path.join(REPO_ROOT, "profile.json")
    config_path = os.path.join(REPO_ROOT, "config.json")

    current_profile = load_json(profile_path)
    config = load_json(config_path)

    try:
        updated_profile = update_profile(current_profile, issue_body, config)

        # 计算变更摘要
        changes = []
        if updated_profile.get("papers", {}).get("ccf_a_for_application") != current_profile.get("papers", {}).get("ccf_a_for_application"):
            changes.append(f"CCF-A论文数：{current_profile['papers']['ccf_a_for_application']} → {updated_profile['papers']['ccf_a_for_application']}")
        if updated_profile.get("title") != current_profile.get("title"):
            changes.append(f"职称：{current_profile['title']} → {updated_profile['title']}")
        old_applied = len(current_profile.get("applied_projects", []))
        new_applied = len(updated_profile.get("applied_projects", []))
        if new_applied != old_applied:
            changes.append(f"申报项目：{old_applied}条 → {new_applied}条")

        save_json(profile_path, updated_profile)
        print("[update_profile] 档案更新完成")

        # 回复 issue
        summary = "\n".join(f"- {c}" for c in changes) if changes else "- 档案已更新"
        comment = f"""✅ 档案已自动更新

**变更摘要：**
{summary}

更新时间：{updated_profile.get('last_updated', '今天')}

*后台将在下次每日扫描时（明天08:00）重新计算所有机会匹配度。*"""

        post_issue_comment(issue_number, comment)
        close_issue(issue_number)

    except json.JSONDecodeError as e:
        print(f"[error] LLM 返回内容不是合法 JSON：{e}")
        post_issue_comment(issue_number, f"❌ 档案更新失败：LLM 返回格式错误，请重试或手动更新 profile.json。\n\n错误：{e}")
        sys.exit(1)
    except Exception as e:
        print(f"[error] 更新失败：{e}")
        post_issue_comment(issue_number, f"❌ 档案更新失败：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
