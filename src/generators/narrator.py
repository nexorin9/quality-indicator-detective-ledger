"""
叙事生成器 - 异常故事链生成
LLM仅用于生成整句叙述（非判别），规则兜底生成结构化描述
"""
import os
import uuid
from typing import Optional, Dict, Any, List
from datetime import datetime


class NarrativeGenerator:
    """叙事生成器：根据异常组生成异常故事链"""

    def __init__(self, db_path: Optional[str] = None):
        """
        初始化叙事生成器

        Args:
            db_path: 数据库路径（可选）
        """
        self.db_path = db_path
        self._api_key = os.environ.get("LLM_API_KEY", "")
        self._use_llm = bool(self._api_key)

    def generate_story(
        self,
        anomaly_group: Dict[str, Any],
        correlation_data: Optional[List[Dict[str, Any]]] = None,
        use_llm: bool = True
    ) -> str:
        """
        生成异常故事链叙述

        Args:
            anomaly_group: 异常组数据
            correlation_data: 相关性数据（用于因果链描述）
            use_llm: 是否优先使用LLM生成

        Returns:
            str: 生成的叙述文本
        """
        # 如果可以使用LLM且用户选择使用
        if use_llm and self._use_llm:
            try:
                return self._generate_llm_narrative(anomaly_group, correlation_data)
            except Exception as e:
                print(f"LLM生成失败，使用规则兜底: {e}")
                return self.generate_fallback_narrative(anomaly_group, correlation_data)
        else:
            return self.generate_fallback_narrative(anomaly_group, correlation_data)

    def _generate_llm_narrative(
        self,
        anomaly_group: Dict[str, Any],
        correlation_data: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """
        使用LLM生成异常叙事

        Args:
            anomaly_group: 异常组数据
            correlation_data: 相关性数据

        Returns:
            str: LLM生成的叙述文本
        """
        # 构建提示词
        dept = anomaly_group.get("dept_name", "全院")
        time_period = anomaly_group.get("time_window_start", "未知时间")
        indicators = anomaly_group.get("indicators", [])
        severity = anomaly_group.get("severity_level", "未知")
        severity_score = anomaly_group.get("severity_score", 0)
        possible_causes = anomaly_group.get("possible_causes", "")

        # 构建相关性描述
        correlation_desc = ""
        if correlation_data:
            corr_list = []
            for corr in correlation_data[:3]:  # 最多使用3条相关性
                ind_a = corr.get("indicator_a", "")
                ind_b = corr.get("indicator_b", "")
                lag = corr.get("lag", 0)
                corr_val = corr.get("correlation", 0)
                if lag > 0:
                    corr_list.append(f"{ind_a}领先{ind_b}约{lag}个月（相关系数{abs(corr_val):.2f}）")
                else:
                    corr_list.append(f"{ind_a}与{ind_b}同步相关（相关系数{abs(corr_val):.2f}）")
            if corr_list:
                correlation_desc = "；".join(corr_list)

        prompt = f"""你是一位医院质控分析师，需要为以下异常指标组合生成一段简洁的「异常故事链」叙述。

## 异常背景
- 科室：{dept}
- 时间：{time_period}
- 涉及指标：{', '.join(indicators) if indicators else '未知'}
- 严重等级：{severity}（评分{severity_score}）
- 可能原因：{possible_causes}

## 相关性信息
{correlation_desc if correlation_desc else '无显著相关性数据'}

## 要求
1. 生成一段50-150字的中文叙述
2. 包含：时间、地点、异常表现、可能的因果关系
3. 语言风格：中式医院质控语境，专业但不晦涩
4. 避免使用"检察官/法官/有罪推定"等西式律政隐喻
5. 可以使用"可能是因为"、"初步判断"、"建议进一步核查"等中性表述
6. 不输出任何额外解释，直接输出叙述文本

请生成叙述："""

        # 调用LLM API
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=self._api_key)

            response = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=300,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )

            narrative = response.content[0].text.strip()
            return narrative

        except ImportError:
            # 如果没有安装anthropic SDK，尝试使用requests调用API
            return self._call_llm_via_api(prompt)
        except Exception as e:
            raise Exception(f"LLM调用失败: {e}")

    def _call_llm_via_api(self, prompt: str) -> str:
        """通过API直接调用LLM"""
        try:
            import requests

            # 兼容多种API格式
            api_key = self._api_key

            # 尝试Anthropic API格式
            response = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json"
                },
                json={
                    "model": "claude-sonnet-4-20250514",
                    "max_tokens": 300,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ]
                },
                timeout=30
            )

            if response.status_code == 200:
                result = response.json()
                return result["content"][0]["text"].strip()
            else:
                raise Exception(f"API返回错误: {response.status_code}")

        except Exception as e:
            raise Exception(f"API调用失败: {e}")

    def generate_fallback_narrative(
        self,
        anomaly_group: Dict[str, Any],
        correlation_data: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """
        纯规则生成结构化描述（兜底方案）

        Args:
            anomaly_group: 异常组数据
            correlation_data: 相关性数据

        Returns:
            str: 规则生成的结构化描述
        """
        dept = anomaly_group.get("dept_name", "全院")
        time_period = anomaly_group.get("time_window_start", "未知时间")
        indicators = anomaly_group.get("indicators", [])
        severity = anomaly_group.get("severity_level", "未知")
        severity_score = anomaly_group.get("severity_score", 0)
        possible_causes = anomaly_group.get("possible_causes", "")
        indicator_count = anomaly_group.get("indicator_count", 0)
        max_deviation = anomaly_group.get("max_deviation_ratio", 0)

        # 构建核心叙事
        parts = []

        # 时间地点
        parts.append(f"{dept}{time_period}期间")

        # 异常表现
        if indicators:
            if len(indicators) == 1:
                parts.append(f"{indicators[0]}出现异常波动")
            elif len(indicators) == 2:
                parts.append(f"{indicators[0]}和{indicators[1]}同时出现异常")
            else:
                parts.append(f"涉及{indicator_count}项指标异常，包括{indicators[0]}、{indicators[1]}等")

        # 偏离程度
        if max_deviation > 0:
            deviation_percent = int(max_deviation * 100)
            parts.append(f"最大偏离基准约{deviation_percent}%")

        # 严重等级
        severity_desc = {
            "高": "风险较高",
            "中": "需关注",
            "低": "初步异常"
        }.get(severity, "待观察")

        parts.append(f"({severity_desc})")

        # 因果关系
        if correlation_data:
            causal_chains = self._extract_causal_chains(correlation_data, indicators)
            if causal_chains:
                parts.append("；".join(causal_chains))

        # 可能原因
        if possible_causes and possible_causes != "需进一步分析具体指标组合确定根因":
            parts.append(f"初步判断：{possible_causes}")

        return "".join(parts)

    def _extract_causal_chains(
        self,
        correlation_data: List[Dict[str, Any]],
        indicators: List[str]
    ) -> List[str]:
        """
        从相关性数据中提取因果链信息

        Args:
            correlation_data: 相关性数据
            indicators: 异常指标列表

        Returns:
            List[str]: 因果链描述列表
        """
        chains = []
        indicator_set = set(indicators)

        for corr in correlation_data:
            ind_a = corr.get("indicator_a", "")
            ind_b = corr.get("indicator_b", "")
            lag = corr.get("lag", 0)
            correlation = corr.get("correlation", 0)

            # 只处理与异常指标相关的相关性
            if ind_a in indicator_set or ind_b in indicator_set:
                if lag > 0:
                    chains.append(
                        f"{ind_a}领先{ind_b}约{lag}个月，存在因果关联（r={correlation:.2f}）"
                    )
                elif abs(correlation) >= 0.8:
                    chains.append(
                        f"{ind_a}与{ind_b}存在强同步相关（r={correlation:.2f}）"
                    )

        return chains[:2]  # 最多返回2条因果链

    def save_narrative(
        self,
        group_id: str,
        story_text: str,
        key_indicators: Optional[List[str]] = None,
        causal_chain: Optional[str] = None,
        recommendation: Optional[str] = None,
        generated_by: str = "rule"
    ) -> bool:
        """
        将叙事保存到数据库

        Args:
            group_id: 异常组ID
            story_text: 叙事文本
            key_indicators: 关键指标列表
            causal_chain: 因果链描述
            recommendation: 建议
            generated_by: 生成方式（"llm" 或 "rule"）

        Returns:
            bool: 保存是否成功
        """
        try:
            from src.db import get_connection

            narrative_id = f"NAR_{uuid.uuid4().hex[:8]}"
            key_indicators_str = ",".join(key_indicators) if key_indicators else ""

            conn = get_connection(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO narratives (
                    narrative_id, group_id, story_text, key_indicators,
                    causal_chain, recommendation, generated_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                narrative_id,
                group_id,
                story_text,
                key_indicators_str,
                causal_chain or "",
                recommendation or "",
                generated_by
            ))

            conn.commit()
            conn.close()

            return True

        except Exception as e:
            print(f"保存叙事失败: {e}")
            return False

    def generate_narrative_for_group(
        self,
        anomaly_group: Dict[str, Any],
        correlation_data: Optional[List[Dict[str, Any]]] = None,
        save_to_db: bool = True
    ) -> Dict[str, Any]:
        """
        为异常组生成完整叙事（包含元数据）

        Args:
            anomaly_group: 异常组数据
            correlation_data: 相关性数据
            save_to_db: 是否保存到数据库

        Returns:
            Dict: 包含叙事ID和内容的字典
        """
        group_id = anomaly_group.get("group_id", "")

        # 生成叙事文本
        use_llm = self._use_llm
        story_text = self.generate_story(anomaly_group, correlation_data, use_llm=use_llm)

        # 确定生成方式
        generated_by = "llm" if (use_llm and self._use_llm) else "rule"

        # 提取关键指标
        key_indicators = anomaly_group.get("indicators", [])[:3]

        # 提取因果链
        causal_chain = ""
        if correlation_data:
            chains = self._extract_causal_chains(correlation_data, key_indicators)
            causal_chain = "；".join(chains)

        # 生成建议
        recommendation = self._generate_recommendation(anomaly_group)

        # 保存到数据库
        if save_to_db:
            self.save_narrative(
                group_id=group_id,
                story_text=story_text,
                key_indicators=key_indicators,
                causal_chain=causal_chain,
                recommendation=recommendation,
                generated_by=generated_by
            )

        return {
            "narrative_id": f"NAR_{uuid.uuid4().hex[:8]}",
            "group_id": group_id,
            "story_text": story_text,
            "key_indicators": key_indicators,
            "causal_chain": causal_chain,
            "recommendation": recommendation,
            "generated_by": generated_by
        }

    def _generate_recommendation(self, anomaly_group: Dict[str, Any]) -> str:
        """
        根据异常组生成建议

        Args:
            anomaly_group: 异常组数据

        Returns:
            str: 建议文本
        """
        severity = anomaly_group.get("severity_level", "低")
        possible_causes = anomaly_group.get("possible_causes", "")
        indicators = anomaly_group.get("indicators", [])

        recommendations = []

        # 根据严重等级建议
        if severity == "高":
            recommendations.append("建议质控办优先核查")
        elif severity == "中":
            recommendations.append("建议科室负责人关注")
        else:
            recommendations.append("建议持续监测")

        # 根据可能原因建议
        if "药品" in possible_causes or "药占比" in " ".join(indicators):
            recommendations.append("检查药品使用合理性，必要时开展处方点评")

        if "住院" in possible_causes or "再入院率" in " ".join(indicators):
            recommendations.append("核查出院标准执行情况，加强随访管理")

        if "费用" in possible_causes or "均次费用" in " ".join(indicators):
            recommendations.append("审核费用结构，排查异常收费项目")

        return "；".join(recommendations) if recommendations else "建议结合临床实际进一步分析"


if __name__ == "__main__":
    # 测试叙事生成器
    from src.db import init_db

    # 初始化数据库
    init_db()

    # 创建测试异常组
    test_group = {
        "group_id": "GRP_test001",
        "dept_name": "内科",
        "time_window_start": "2024-03",
        "severity_level": "高",
        "severity_score": 82.5,
        "indicators": ["均次费用", "药占比", "处方合格率"],
        "indicator_count": 3,
        "max_deviation_ratio": 0.35,
        "possible_causes": "药品使用异常，可能存在大处方或药品滥用"
    }

    test_correlation = [
        {
            "indicator_a": "均次费用",
            "indicator_b": "药占比",
            "lag": 1,
            "correlation": 0.85
        }
    ]

    generator = NarrativeGenerator()

    # 测试规则生成
    print("=== 规则生成叙事 ===")
    fallback = generator.generate_fallback_narrative(test_group, test_correlation)
    print(fallback)
    print()

    # 测试完整生成
    print("=== 完整叙事生成 ===")
    result = generator.generate_narrative_for_group(test_group, test_correlation)
    print(f"叙事ID: {result['narrative_id']}")
    print(f"生成方式: {result['generated_by']}")
    print(f"叙事内容: {result['story_text']}")
    print(f"因果链: {result['causal_chain']}")
    print(f"建议: {result['recommendation']}")