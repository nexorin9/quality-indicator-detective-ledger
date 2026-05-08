"""
PDF报告导出模块 - 使用reportlab生成PDF版异常报告
"""
import os
from datetime import datetime
from typing import Optional, List, Dict, Any
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.colors import HexColor, black, white
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image, KeepTogether
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics import renderPDF


class PdfExporter:
    """PDF报告导出器"""

    # 颜色定义
    HEADER_BG = HexColor("#2c3e50")
    SUBHEADER_BG = HexColor("#34495e")
    HIGHLIGHT = HexColor("#e74c3c")
    WARNING = HexColor("#f39c12")
    SUCCESS = HexColor("#27ae60")
    BORDER_COLOR = HexColor("#bdc3c7")

    def __init__(self, output_path: Optional[str] = None):
        """
        初始化PDF导出器

        Args:
            output_path: 输出文件路径
        """
        self.output_path = output_path or "quality_report.pdf"
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """设置自定义样式"""
        # 标题样式
        self.styles.add(ParagraphStyle(
            name="ReportTitle",
            parent=self.styles["Heading1"],
            fontSize=24,
            textColor=self.HEADER_BG,
            spaceAfter=20,
            alignment=TA_CENTER
        ))

        # 副标题样式
        self.styles.add(ParagraphStyle(
            name="ReportSubtitle",
            parent=self.styles["Normal"],
            fontSize=12,
            textColor=HexColor("#7f8c8d"),
            spaceAfter=30,
            alignment=TA_CENTER
        ))

        # 章节标题
        self.styles.add(ParagraphStyle(
            name="SectionTitle",
            parent=self.styles["Heading2"],
            fontSize=16,
            textColor=self.HEADER_BG,
            spaceBefore=20,
            spaceAfter=10
        ))

        # 小节标题
        self.styles.add(ParagraphStyle(
            name="SubsectionTitle",
            parent=self.styles["Heading3"],
            fontSize=12,
            textColor=self.SUBHEADER_BG,
            spaceBefore=15,
            spaceAfter=8
        ))

        # 正文样式
        self.styles.add(ParagraphStyle(
            name="ReportBody",
            parent=self.styles["Normal"],
            fontSize=10,
            leading=14,
            spaceAfter=8
        ))

        # 高亮文本
        self.styles.add(ParagraphStyle(
            name="Highlight",
            parent=self.styles["Normal"],
            fontSize=10,
            textColor=self.HIGHLIGHT,
            fontName="Helvetica-Bold"
        ))

        # 表格标题
        self.styles.add(ParagraphStyle(
            name="TableTitle",
            parent=self.styles["Normal"],
            fontSize=10,
            fontName="Helvetica-Bold",
            spaceBefore=10,
            spaceAfter=5
        ))

    def export_summary(
        self,
        doc: SimpleDocTemplate,
        summary_data: Dict[str, Any]
    ) -> List:
        """
        生成摘要页

        Args:
            doc: PDF文档对象
            summary_data: 摘要数据，包含：
                - report_title: 报告标题
                - report_date: 报告日期
                - total_anomalies: 异常总数
                - high_severity_count: 高危异常数
                - medium_severity_count: 中危异常数
                - low_severity_count: 低危异常数
                - total_indicators: 监测指标数
                - analysis_period: 分析周期
                - dept_name: 科室名称（可选）
                - generated_by: 生成方式

        Returns:
            List: ReportLab元素列表
        """
        elements = []

        # 报告标题
        elements.append(Paragraph(
            summary_data.get("report_title", "质控指标异常分析报告"),
            self.styles["ReportTitle"]
        ))

        # 报告信息
        report_date = summary_data.get("report_date", datetime.now().strftime("%Y-%m-%d %H:%M"))
        analysis_period = summary_data.get("analysis_period", "未知")
        dept_name = summary_data.get("dept_name", "全院")

        info_text = f"""
        <b>报告日期：</b>{report_date}&nbsp;&nbsp;&nbsp;&nbsp;
        <b>分析周期：</b>{analysis_period}&nbsp;&nbsp;&nbsp;&nbsp;
        <b>科室：</b>{dept_name}
        """
        elements.append(Paragraph(info_text, self.styles["ReportSubtitle"]))
        elements.append(Spacer(1, 20))

        # 统计概览
        elements.append(Paragraph("统计概览", self.styles["SectionTitle"]))

        # 创建统计卡片
        total_anomalies = summary_data.get("total_anomalies", 0)
        high_count = summary_data.get("high_severity_count", 0)
        medium_count = summary_data.get("medium_severity_count", 0)
        low_count = summary_data.get("low_severity_count", 0)
        total_indicators = summary_data.get("total_indicators", 0)

        stats_data = [
            ["指标类别", "数量", "说明"],
            ["监测指标总数", str(total_indicators), "本次纳入分析的指标项"],
            ["异常组总数", str(total_anomalies), "检测到的关联异常组"],
            ["高危异常", str(high_count), "需优先处理"],
            ["中危异常", str(medium_count), "需关注"],
            ["低危异常", str(low_count), "持续监测"]
        ]

        stats_table = Table(stats_data, colWidths=[120, 80, 250])
        stats_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), self.HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
            ("BACKGROUND", (0, 1), (-1, -1), white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, HexColor("#f8f9fa")]),
            ("BACKGROUND", (0, 3), (-1, 3), HexColor("#ffebee")),  # 高危行
            ("TEXTCOLOR", (0, 3), (-1, 3), self.HIGHLIGHT),
            ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
        ]))

        elements.append(stats_table)
        elements.append(Spacer(1, 30))

        # 生成方式
        generated_by = summary_data.get("generated_by", "规则引擎")
        elements.append(Paragraph(
            f"<i>本报告由 {generated_by} 自动生成</i>",
            self.styles["ReportBody"]
        ))

        return elements

    def export_correlation_matrix(
        self,
        doc: SimpleDocTemplate,
        correlation_data: List[Dict[str, Any]]
    ) -> List:
        """
        生成相关系数矩阵图

        Args:
            doc: PDF文档对象
            correlation_data: 相关性数据列表，每项包含：
                - indicator_a: 指标A
                - indicator_b: 指标B
                - correlation: 相关系数
                - p_value: P值
                - time_lag_days: 时间滞后天数

        Returns:
            List: ReportLab元素列表
        """
        elements = []
        elements.append(Paragraph("指标相关性分析", self.styles["SectionTitle"]))

        if not correlation_data:
            elements.append(Paragraph(
                "暂无相关性数据",
                self.styles["ReportBody"]
            ))
            return elements

        # 提取所有指标
        indicators = set()
        for item in correlation_data:
            indicators.add(item.get("indicator_a", ""))
            indicators.add(item.get("indicator_b", ""))
        indicators = sorted([i for i in indicators if i])

        if len(indicators) == 0:
            elements.append(Paragraph(
                "无有效指标数据",
                self.styles["ReportBody"]
            ))
            return elements

        # 如果指标太多，限制显示
        display_indicators = indicators[:10]
        n = len(display_indicators)

        # 构建矩阵数据
        matrix_data = [["" for _ in range(n + 1)] for _ in range(n + 1)]
        matrix_data[0][0] = "指标"

        # 填充指标名称
        for j, ind in enumerate(display_indicators):
            short_name = ind[:8] + "..." if len(ind) > 8 else ind
            matrix_data[0][j + 1] = short_name
            matrix_data[j + 1][0] = short_name

        # 填充相关系数
        corr_map = {}
        for item in correlation_data:
            key = (item.get("indicator_a", ""), item.get("indicator_b", ""))
            corr_map[key] = item.get("correlation", 0)

        for i, ind_a in enumerate(display_indicators):
            for j, ind_b in enumerate(display_indicators):
                if i == j:
                    matrix_data[i + 1][j + 1] = "1.00"
                else:
                    corr = corr_map.get((ind_a, ind_b), corr_map.get((ind_b, ind_a), None))
                    if corr is not None:
                        matrix_data[i + 1][j + 1] = f"{corr:.2f}"

        # 创建相关系数表格
        col_width = 70 if n <= 5 else 50
        table = Table(matrix_data, colWidths=[80] + [col_width] * n)

        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), self.SUBHEADER_BG),
            ("BACKGROUND", (0, 0), (0, -1), self.SUBHEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), white),
            ("TEXTCOLOR", (0, 0), (0, -1), white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
        ]

        # 为高相关性添加颜色
        for i in range(1, n + 1):
            for j in range(1, n + 1):
                try:
                    val = float(matrix_data[i][j])
                    if abs(val) >= 0.8:
                        style_cmds.append(("BACKGROUND", (j, i), (j, i), HexColor("#ffebee")))
                    elif abs(val) >= 0.6:
                        style_cmds.append(("BACKGROUND", (j, i), (j, i), HexColor("#fff3e0")))
                except (ValueError, IndexError):
                    pass

        table.setStyle(TableStyle(style_cmds))
        elements.append(table)
        elements.append(Spacer(1, 10))

        # 添加图例
        legend_text = """
        <b>图例：</b>数值范围 -1 到 1，绝对值越大表示相关性越强。<br/>
        &nbsp;&nbsp;&nbsp;&nbsp;<font color="#e74c3c">红色背景</font>：强相关（|r|≥0.8）<br/>
        &nbsp;&nbsp;&nbsp;&nbsp;<font color="#f39c12">橙色背景</font>：中等相关（0.6≤|r|＜0.8）
        """
        elements.append(Paragraph(legend_text, self.styles["ReportBody"]))

        # 列出强相关性对
        strong_corr = [c for c in correlation_data if abs(c.get("correlation", 0)) >= 0.7]
        if strong_corr:
            elements.append(Spacer(1, 15))
            elements.append(Paragraph("强相关性指标对", self.styles["SubsectionTitle"]))

            strong_data = [["指标A", "指标B", "相关系数", "时间滞后"]]
            for corr in sorted(strong_corr, key=lambda x: -abs(x.get("correlation", 0)))[:10]:
                strong_data.append([
                    corr.get("indicator_a", ""),
                    corr.get("indicator_b", ""),
                    f"{corr.get('correlation', 0):.3f}",
                    f"{corr.get('time_lag_days', 0)}天"
                ])

            strong_table = Table(strong_data, colWidths=[150, 150, 100, 80])
            strong_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), self.HEADER_BG),
                ("TEXTCOLOR", (0, 0), (-1, 0), white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, HexColor("#f8f9fa")]),
            ]))
            elements.append(strong_table)

        return elements

    def export_anomaly_groups(
        self,
        doc: SimpleDocTemplate,
        anomaly_groups: List[Dict[str, Any]]
    ) -> List:
        """
        生成异常组清单

        Args:
            doc: PDF文档对象
            anomaly_groups: 异常组列表，每项包含：
                - group_id: 异常组ID
                - group_type: 异常类型
                - severity_level: 严重等级
                - severity_score: 严重度评分
                - dept_name: 科室
                - time_window_start: 开始时间
                - time_window_end: 结束时间
                - description: 描述
                - possible_causes: 可能原因
                - indicators: 关联指标列表

        Returns:
            List: ReportLab元素列表
        """
        elements = []
        elements.append(Paragraph("异常组清单", self.styles["SectionTitle"]))

        if not anomaly_groups:
            elements.append(Paragraph(
                "暂无异常组数据",
                self.styles["ReportBody"]
            ))
            return elements

        # 按严重等级排序
        severity_order = {"高": 0, "中": 1, "低": 2}
        sorted_groups = sorted(
            anomaly_groups,
            key=lambda x: (severity_order.get(x.get("severity_level", "低"), 2), -x.get("severity_score", 0))
        )

        for idx, group in enumerate(sorted_groups):
            group_id = group.get("group_id", f"GRP_{idx:04d}")
            severity = group.get("severity_level", "低")
            severity_score = group.get("severity_score", 0)
            dept = group.get("dept_name", "全院")
            time_start = group.get("time_window_start", "未知")
            time_end = group.get("time_window_end", "未知")
            description = group.get("description", "")
            possible_causes = group.get("possible_causes", "待分析")
            indicators = group.get("indicators", [])

            # 异常组卡片
            card_data = [
                [f"异常组 #{idx + 1}: {group_id}", f"严重等级: {severity} ({severity_score:.1f})"],
            ]

            # 选择卡片样式
            if severity == "高":
                header_bg = self.HIGHLIGHT
            elif severity == "中":
                header_bg = self.WARNING
            else:
                header_bg = self.SUCCESS

            card_table = Table(card_data, colWidths=[350, 130])
            card_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), header_bg),
                ("TEXTCOLOR", (0, 0), (-1, -1), white),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("ALIGN", (0, 0), (0, 0), "LEFT"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]))

            elements.append(KeepTogether([card_table, Spacer(1, 5)]))

            # 详细信息表格
            indicators_str = ", ".join(indicators) if indicators else "未知"
            detail_data = [
                ["科室", dept, "时间范围", f"{time_start} 至 {time_end}"],
                ["涉及指标", indicators_str, "", ""],
                ["异常描述", description or "多项指标同时异常", "", ""],
                ["可能原因", possible_causes, "", ""],
            ]

            detail_table = Table(
                [[d[0], d[1], d[2], d[3]] for d in detail_data],
                colWidths=[80, 200, 80, 120]
            )
            detail_table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
                ("BACKGROUND", (0, 0), (0, -1), HexColor("#f8f9fa")),
                ("BACKGROUND", (2, 0), (2, -1), HexColor("#f8f9fa")),
                ("SPAN", (1, 1), (3, 1)),  # 指标行跨越
                ("SPAN", (1, 2), (3, 2)),  # 描述行跨越
                ("SPAN", (1, 3), (3, 3)),  # 原因行跨越
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ]))

            elements.append(detail_table)
            elements.append(Spacer(1, 15))

            # 每页最多10个异常组
            if (idx + 1) % 10 == 0 and idx < len(sorted_groups) - 1:
                elements.append(PageBreak())

        return elements

    def export_narratives(
        self,
        doc: SimpleDocTemplate,
        narratives: List[Dict[str, Any]]
    ) -> List:
        """
        生成叙事页

        Args:
            doc: PDF文档对象
            narratives: 叙事列表，每项包含：
                - narrative_id: 叙事ID
                - group_id: 关联异常组ID
                - story_text: 叙事文本
                - key_indicators: 关键指标
                - causal_chain: 因果链
                - recommendation: 建议
                - generated_by: 生成方式
                - created_at: 创建时间

        Returns:
            List: ReportLab元素列表
        """
        elements = []
        elements.append(Paragraph("异常故事链叙事", self.styles["SectionTitle"]))

        if not narratives:
            elements.append(Paragraph(
                "暂无叙事数据",
                self.styles["ReportBody"]
            ))
            return elements

        for idx, narrative in enumerate(narratives):
            narrative_id = narrative.get("narrative_id", f"NAR_{idx:04d}")
            group_id = narrative.get("group_id", "")
            story_text = narrative.get("story_text", "")
            key_indicators = narrative.get("key_indicators", [])
            causal_chain = narrative.get("causal_chain", "")
            recommendation = narrative.get("recommendation", "")
            generated_by = narrative.get("generated_by", "规则")
            created_at = narrative.get("created_at", "")

            if isinstance(key_indicators, str):
                key_indicators = [k.strip() for k in key_indicators.split(",") if k.strip()]

            # 叙事卡片
            card_header = [
                [f"叙事 #{idx + 1}: {narrative_id}", f"关联组: {group_id}"]
            ]

            header_table = Table(card_header, colWidths=[300, 180])
            header_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), self.SUBHEADER_BG),
                ("TEXTCOLOR", (0, 0), (-1, -1), white),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (0, 0), "LEFT"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))

            elements.append(KeepTogether([header_table, Spacer(1, 5)]))

            # 叙事内容
            content_data = [
                ["故事链描述"],
                [Paragraph(story_text, self.styles["ReportBody"])],
            ]

            content_table = Table([[d[0]] for d in content_data], colWidths=[480])
            content_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#ecf0f1")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("FONTSIZE", (0, 1), (-1, 1), 10),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ]))

            elements.append(content_table)
            elements.append(Spacer(1, 8))

            # 补充信息
            meta_data = [
                ["关键指标", "因果链", "处理建议"],
                [
                    ", ".join(key_indicators) if key_indicators else "无",
                    causal_chain or "无显著因果关联",
                    recommendation or "建议结合实际进一步分析"
                ],
                ["生成方式", "生成时间", ""],
                [generated_by, created_at, ""],
            ]

            meta_table = Table(
                [[d[0], d[1], d[2]] for d in meta_data],
                colWidths=[100, 190, 190]
            )
            meta_table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#f8f9fa")),
                ("BACKGROUND", (0, 2), (-1, 2), HexColor("#f8f9fa")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ]))

            elements.append(meta_table)
            elements.append(Spacer(1, 20))

            # 每3个叙事后分页
            if (idx + 1) % 3 == 0 and idx < len(narratives) - 1:
                elements.append(PageBreak())

        return elements

    def export_root_cause_report(
        self,
        doc: SimpleDocTemplate,
        root_cause_data: List[Dict[str, Any]],
        root_cause_summary: Optional[Dict[str, Any]] = None
    ) -> List:
        """
        生成根因报告页

        Args:
            doc: PDF文档对象
            root_cause_data: 根因数据列表，每项包含：
                - root_cause_indicator: 根因指标
                - group_id: 异常组ID
                - dept_name: 科室名称
                - earliest_trigger_time: 最早触发时间
                - affected_indicators: 受影响指标列表
                - affected_count: 受影响指标数
                - direct_effect_count: 直接效应数
                - correlation_strength: 相关性强度
                - chain_length: 因果链长度
                - description: 根因描述
            root_cause_summary: 根因汇总数据（可选），包含：
                - total_root_causes: 根因总数
                - departments: 涉及科室列表
                - summary: 摘要文本

        Returns:
            List: ReportLab元素列表
        """
        elements = []
        elements.append(Paragraph("异常根因追溯报告", self.styles["SectionTitle"]))

        if not root_cause_data:
            elements.append(Paragraph(
                "暂无根因数据",
                self.styles["ReportBody"]
            ))
            return elements

        # 汇总统计
        if root_cause_summary:
            total_rc = root_cause_summary.get("total_root_causes", len(root_cause_data))
            departments = root_cause_summary.get("departments", [])
            summary_text = root_cause_summary.get("summary", "")

            summary_data = [
                ["根因统计项", "数值"],
                ["根因总数", str(total_rc)],
                ["涉及科室数", str(len(departments))],
                ["科室列表", ", ".join(departments) if departments else "全院"],
            ]

            summary_table = Table(summary_data, colWidths=[150, 330])
            summary_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), self.SUBHEADER_BG),
                ("TEXTCOLOR", (0, 0), (-1, 0), white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
                ("BACKGROUND", (0, 1), (0, -1), HexColor("#f8f9fa")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            elements.append(summary_table)
            elements.append(Spacer(1, 15))

            # 摘要说明
            if summary_text:
                elements.append(Paragraph(
                    f"<b>分析摘要：</b>{summary_text}",
                    self.styles["ReportBody"]
                ))
                elements.append(Spacer(1, 20))

        # 按科室分组显示根因
        by_dept: Dict[str, List[Dict[str, Any]]] = {}
        for rc in root_cause_data:
            dept = rc.get("dept_name", "全院")
            if dept not in by_dept:
                by_dept[dept] = []
            by_dept[dept].append(rc)

        for dept_name, dept_root_causes in by_dept.items():
            elements.append(Paragraph(
                f"科室：{dept_name}（{len(dept_root_causes)}个根因）",
                self.styles["SubsectionTitle"]
            ))

            for idx, rc in enumerate(dept_root_causes):
                indicator = rc.get("root_cause_indicator", "未知")
                group_id = rc.get("group_id", "")
                trigger_time = rc.get("earliest_trigger_time", "未知")
                affected_count = rc.get("affected_count", 0)
                direct_count = rc.get("direct_effect_count", 0)
                correlation = rc.get("correlation_strength", 0)
                chain_length = rc.get("chain_length", 0)
                description = rc.get("description", "")
                affected_indicators = rc.get("affected_indicators", [])

                # 根因卡片
                card_data = [
                    [f"根因 #{idx + 1}: {indicator}", f"关联组: {group_id}"]
                ]

                card_table = Table(card_data, colWidths=[300, 180])
                card_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), self.HEADER_BG),
                    ("TEXTCOLOR", (0, 0), (-1, -1), white),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 11),
                    ("ALIGN", (0, 0), (0, 0), "LEFT"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]))

                elements.append(KeepTogether([card_table, Spacer(1, 5)]))

                # 根因详情
                affected_str = ", ".join(affected_indicators[:5])
                if len(affected_indicators) > 5:
                    affected_str += f"等{len(affected_indicators)}项"

                # 相关性强度颜色
                if correlation >= 0.8:
                    corr_color = self.HIGHLIGHT
                elif correlation >= 0.6:
                    corr_color = self.WARNING
                else:
                    corr_color = black

                detail_data = [
                    ["最早触发时间", trigger_time, "因果链长度", f"{chain_length}层"],
                    ["受影响指标数", str(affected_count), "直接效应数", str(direct_count)],
                    ["相关性强度", f"{correlation:.4f}", "影响指标", affected_str],
                ]

                detail_table = Table(
                    [[d[0], d[1], d[2], d[3]] for d in detail_data],
                    colWidths=[100, 140, 100, 140]
                )

                style_cmds = [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
                    ("BACKGROUND", (0, 0), (0, -1), HexColor("#f8f9fa")),
                    ("BACKGROUND", (2, 0), (2, -1), HexColor("#f8f9fa")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("TEXTCOLOR", (1, 2), (1, 2), corr_color),
                    ("FONTNAME", (1, 2), (1, 2), "Helvetica-Bold"),
                ]
                detail_table.setStyle(TableStyle(style_cmds))

                elements.append(detail_table)
                elements.append(Spacer(1, 5))

                # 根因描述
                if description:
                    desc_data = [["根因描述"], [Paragraph(description, self.styles["ReportBody"])]]
                    desc_table = Table([[d[0]] for d in desc_data], colWidths=[480])
                    desc_table.setStyle(TableStyle([
                        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#ecf0f1")),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 9),
                        ("FONTSIZE", (0, 1), (-1, 1), 10),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BOX", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ]))
                    elements.append(desc_table)

                elements.append(Spacer(1, 15))

            elements.append(Spacer(1, 10))

        return elements

    def export_full_report(
        self,
        output_path: Optional[str] = None,
        summary_data: Optional[Dict[str, Any]] = None,
        correlation_data: Optional[List[Dict[str, Any]]] = None,
        anomaly_groups: Optional[List[Dict[str, Any]]] = None,
        narratives: Optional[List[Dict[str, Any]]] = None,
        root_cause_data: Optional[List[Dict[str, Any]]] = None,
        root_cause_summary: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        生成完整PDF报告

        Args:
            output_path: 输出文件路径
            summary_data: 摘要数据
            correlation_data: 相关性数据
            anomaly_groups: 异常组数据
            narratives: 叙事数据

        Returns:
            str: 生成的文件路径
        """
        output_path = output_path or self.output_path

        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=2 * cm,
            leftMargin=2 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm
        )

        elements = []

        # 摘要页
        if summary_data:
            elements.extend(self.export_summary(doc, summary_data))
            elements.append(PageBreak())

        # 相关性分析页
        if correlation_data:
            elements.extend(self.export_correlation_matrix(doc, correlation_data))
            elements.append(PageBreak())

        # 异常组清单页
        if anomaly_groups:
            elements.extend(self.export_anomaly_groups(doc, anomaly_groups))
            elements.append(PageBreak())

        # 叙事页
        if narratives:
            elements.extend(self.export_narratives(doc, narratives))

        # 根因报告页
        if root_cause_data:
            elements.append(PageBreak())
            elements.extend(self.export_root_cause_report(doc, root_cause_data, root_cause_summary))

        # 构建PDF
        doc.build(elements)

        return output_path


def export_report(
    output_path: str,
    summary_data: Optional[Dict[str, Any]] = None,
    correlation_data: Optional[List[Dict[str, Any]]] = None,
    anomaly_groups: Optional[List[Dict[str, Any]]] = None,
    narratives: Optional[List[Dict[str, Any]]] = None,
    root_cause_data: Optional[List[Dict[str, Any]]] = None,
    root_cause_summary: Optional[Dict[str, Any]] = None
) -> str:
    """
    便捷导出函数

    Args:
        output_path: 输出文件路径
        summary_data: 摘要数据
        correlation_data: 相关性数据
        anomaly_groups: 异常组数据
        narratives: 叙事数据
        root_cause_data: 根因数据
        root_cause_summary: 根因汇总数据

    Returns:
        str: 生成的文件路径
    """
    exporter = PdfExporter(output_path)
    return exporter.export_full_report(
        output_path=output_path,
        summary_data=summary_data,
        correlation_data=correlation_data,
        anomaly_groups=anomaly_groups,
        narratives=narratives,
        root_cause_data=root_cause_data,
        root_cause_summary=root_cause_summary
    )


if __name__ == "__main__":
    # 测试PDF导出
    test_output = "test_report.pdf"

    test_summary = {
        "report_title": "测试质控报告",
        "report_date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "analysis_period": "2024-01 至 2024-03",
        "dept_name": "内科",
        "total_anomalies": 5,
        "high_severity_count": 2,
        "medium_severity_count": 2,
        "low_severity_count": 1,
        "total_indicators": 12,
        "generated_by": "规则引擎"
    }

    test_correlation = [
        {
            "indicator_a": "均次费用",
            "indicator_b": "药占比",
            "correlation": 0.85,
            "p_value": 0.01,
            "time_lag_days": 30
        },
        {
            "indicator_a": "均次费用",
            "indicator_b": "处方合格率",
            "correlation": -0.72,
            "p_value": 0.02,
            "time_lag_days": 0
        }
    ]

    test_anomalies = [
        {
            "group_id": "GRP_001",
            "group_type": "关联异常",
            "severity_level": "高",
            "severity_score": 85.5,
            "dept_name": "内科",
            "time_window_start": "2024-02",
            "time_window_end": "2024-03",
            "description": "均次费用和药占比同时异常",
            "possible_causes": "药品使用异常",
            "indicators": ["均次费用", "药占比"]
        }
    ]

    test_narratives = [
        {
            "narrative_id": "NAR_001",
            "group_id": "GRP_001",
            "story_text": "内科2024年2-3月期间，均次费用和药占比同时出现异常波动，最大偏离基准约35%。初步判断：药品使用异常，可能存在大处方或药品滥用。均次费用领先药占比约1个月，存在因果关联（r=0.85）。",
            "key_indicators": ["均次费用", "药占比"],
            "causal_chain": "均次费用领先药占比约1个月，存在因果关联（r=0.85）",
            "recommendation": "建议质控办优先核查；检查药品使用合理性，必要时开展处方点评",
            "generated_by": "规则",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
    ]

    result = export_report(
        test_output,
        summary_data=test_summary,
        correlation_data=test_correlation,
        anomaly_groups=test_anomalies,
        narratives=test_narratives
    )

    print(f"PDF报告已生成: {result}")
    print(f"文件大小: {os.path.getsize(result)} bytes")