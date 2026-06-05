"""
每日机会扫描脚本
GitHub Actions 每天 08:00 (北京时间) 自动运行
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from openai import OpenAI

REPO_ROOT = os.path.join(os.path.dirname(__file__), "../..")

SYSTEM_PROMPT = """你是一个专业的中国高校青年教师学术发展顾问。你熟知以下申报规律：

【国家级基金】
- NSFC青年科学基金：每年1月开放，3月中旬截止，年龄≤35岁
- NSFC面上项目：每年1月开放，3月中旬截止，无年龄限制
- 国家重点研发计划青年科学家：视指南，年龄≤40岁

【省部级基金（天津）】
- 天津市自然科学基金青年：每年1-2月，≤35岁
- 天津市自然科学基金面上：每年1-2月，≤55岁
- 天津市教委科研计划：每年10-11月，≤40岁
- 天津市杰出青年科学基金：每年上半年，≤40岁
- 天津市131创新型人才：定期开放，≤40岁
- 天津市高校中青年骨干创新人才：定期开放

【企业/学会基金】
- CCF-腾讯犀牛鸟基金：每年5-6月开放，6月中旬截止
- CCF-百度松果基金：每年6-7月
- CCF-华为胡杨林基金：每年8-9月
- CCF-蚂蚁科研基金：每年3-4月
- 字节跳动豆包大模型基金：约6月

【学术奖项】
- CCF青年科技奖：每年7月13日截止，需要CCF理事/杰出会员提名
- 吴文俊人工智能科学技术奖：每年8-10月，需单位推荐或3名专家提名
- CCF自然科学奖/科技进步奖：每年，适合2029+年份申报

【顶会投稿截止（近似值，每年略有变化）】
- CVPR：每年11月截止
- ICLR：每年9-10月截止
- ICML：每年1-2月截止
- NeurIPS：每年5月截止
- AAAI：每年8月截止
- ACL/EMNLP/NAACL：ACL约1月，EMNLP约5月，NAACL约约11月

【人才项目】
- 优青（优秀青年科学基金）：每年1-3月，年龄≤38/40岁
- 青年长江学者：每年上半年，≤38岁
- 万人计划青年拔尖：视通知，≤40岁

请根据用户档案，生成机会清单。每个机会必须包含精确的 days_until（今天到截止日期的天数，负数=已过期）。
重点关注未来180天内的机会。匹配评分要客观，基于用户真实条件打分（0-100）。
"""

JSON_SCHEMA = {
    "last_updated": "ISO格式时间",
    "next_scan": "明天08:00 ISO格式",
    "daily_summary": "2-3句话的今日总结，包含最紧迫行动",
    "urgent_action": {
        "title": "标题",
        "content": "具体行动描述",
        "days_remaining": "数字",
        "opportunity_id": "对应机会的id"
    },
    "stats": {
        "total_opportunities": "数字",
        "applied": "数字",
        "upcoming_6months": "数字",
        "urgent_7days": "数字",
        "total_potential_funding": "金额范围字符串"
    },
    "opportunities": [
        {
            "id": "唯一标识符",
            "name": "项目全名",
            "category": "award/enterprise/government/talent/paper",
            "category_label": "中文类别",
            "funder": "资助方",
            "amount": "资助金额",
            "deadline": "YYYY-MM-DD",
            "period": "申报周期描述",
            "status": "urgent/upcoming/preparing/future/applied/expired",
            "priority": "high/medium/low",
            "match_score": "0-100整数",
            "match_reasons": ["理由1", "理由2", "理由3"],
            "gaps": ["差距1"],
            "actions": ["行动1（含时间）", "行动2"],
            "requirements": {"key": "value"},
            "days_until": "整数（今天到截止日期的天数）",
            "timeline_start": "YYYY-MM-DD",
            "timeline_end": "YYYY-MM-DD"
        }
    ],
    "radar_data": {
        "categories": ["国家级基金", "省部级基金", "企业基金", "人才项目", "学术奖项", "论文投稿"],
        "coverage": [0, 0, 0, 0, 0, 0],
        "urgency": [0, 0, 0, 0, 0, 0]
    }
}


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


def scan(profile, config):
    today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    six_months = (datetime.now(timezone(timedelta(hours=8))) + timedelta(days=180)).strftime("%Y-%m-%d")

    user_prompt = f"""今天是 {today}（北京时间）。

用户学术档案：
{json.dumps(profile, ensure_ascii=False, indent=2)}

请生成从今天起到未来2年内所有相关机会的完整清单（约15-20条），并重点标注未来6个月（截止 {six_months}）内的紧迫机会。

严格按照以下JSON schema输出，不要有任何其他文字：
{json.dumps(JSON_SCHEMA, ensure_ascii=False, indent=2)}

注意：
1. days_until 必须基于今天 {today} 准确计算
2. 已在 applied_projects 中的项目，状态设为 applied
3. status 规则：days_until<0 → expired，0-14 → urgent，15-60 → upcoming，preparing/future 按情况判断
4. match_score 要客观，考虑用户真实条件和申报门槛
5. 雷达图数据 coverage（已覆盖程度0-100）和 urgency（紧迫度0-100）要基于实际情况计算
"""

    client = get_llm_client(config)
    model = config["model"]

    print(f"[scan] 使用 {config['provider']} / {model} 进行扫描...")

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=8000,
    )

    content = response.choices[0].message.content.strip()

    # 提取 JSON（防止模型在前后添加了 markdown 代码块）
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0].strip()
    elif "```" in content:
        content = content.split("```")[1].split("```")[0].strip()

    data = json.loads(content)
    return data


def main():
    profile_path = os.path.join(REPO_ROOT, "profile.json")
    config_path = os.path.join(REPO_ROOT, "config.json")
    data_path = os.path.join(REPO_ROOT, "data.json")

    if not os.path.exists(profile_path):
        print("[error] profile.json 不存在")
        sys.exit(1)

    profile = load_json(profile_path)
    config = load_json(config_path)

    try:
        data = scan(profile, config)
        save_json(data_path, data)
        print(f"[scan] 完成，共 {len(data.get('opportunities', []))} 条机会，已写入 data.json")
    except json.JSONDecodeError as e:
        print(f"[error] LLM 返回的内容不是合法 JSON：{e}")
        sys.exit(1)
    except Exception as e:
        print(f"[error] 扫描失败：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
