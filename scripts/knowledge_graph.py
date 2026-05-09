#!/usr/bin/env python3
"""
知识图谱可视化系统

功能:
- 用 Neo4j / Obsidian Canvas 可视化:
  - 公司关系网 (供应商/客户/竞争对手)
  - 陈小全观点演变时间线
  - 行业关联图

效果：一眼看出"陈小全对白酒行业的观点变化"
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict, List, Any, Optional, Set
from datetime import datetime
from collections import defaultdict


from kb_config import (

from common import setup_env
setup_env()
    STYLE_BANK, FRAMEWORK_BANK, CASE_BANK, QUOTE_BANK,
    COMPANY_INDEX, COMPILED_DIR, EXTERNAL_DATA_ROOT, OUTPUT_ROOT, DATE_DIR, KNOWLEDGE_GRAPH_DIR
)


class KnowledgeGraphBuilder:
    """知识图谱构建器"""
    
    def __init__(self):
        self.nodes = []
        self.edges = []
        self.node_index = {}  # id → node
    
    def load_company_data(self) -> Dict[str, Any]:
        """加载公司数据"""
        companies = {}
        
        # 从公司索引加载
        index_file = COMPANY_INDEX / "company_index.json"
        if index_file.exists():
            data = json.loads(index_file.read_text(encoding="utf-8"))
            for company in data.get("companies", []):
                name = company.get("name", "")
                companies[name] = company
        
        # 从外部数据加载
        profiles_dir = EXTERNAL_DATA_ROOT / "company_profiles"
        if profiles_dir.exists():
            for profile_file in profiles_dir.glob("*.json"):
                try:
                    data = json.loads(profile_file.read_text(encoding="utf-8"))
                    name = profile_file.stem
                    if name not in companies:
                        companies[name] = {"name": name}
                    companies[name].update({
                        "market_data": data.get("market_summary", {}),
                        "news": data.get("news", [])[:5],
                    })
                except Exception:
                    pass
        
        return companies
    
    def load_chenxiaoquan_viewpoints(self) -> List[Dict[str, Any]]:
        """加载陈小全历史观点"""
        viewpoints = []
        
        # 从风格库加载
        style_file = STYLE_BANK / "style_bank.json"
        if style_file.exists():
            try:
                data = json.loads(style_file.read_text(encoding="utf-8"))
                items = data.get("风格表达", []) if isinstance(data, dict) else []
                for item in items:
                    if isinstance(item, dict) and "context" in item:
                        viewpoints.append({
                            "type": "风格表达",
                            "content": item.get("content", ""),
                            "context": item.get("context", ""),
                            "timestamp": item.get("timestamp", ""),
                        })
            except Exception as e:
                print(f"⚠️ 加载风格库失败：{e}")
        
        # 从金句库加载
        quote_file = QUOTE_BANK / "quote_bank.json"
        if quote_file.exists():
            try:
                data = json.loads(quote_file.read_text(encoding="utf-8"))
                items = data.get("quotes", []) if isinstance(data, dict) else []
                for item in items:
                    if isinstance(item, dict):
                        viewpoints.append({
                            "type": "金句",
                            "content": item.get("content", ""),
                            "topic": item.get("topic", ""),
                            "timestamp": item.get("timestamp", ""),
                        })
            except Exception as e:
                print(f"⚠️ 加载金句库失败：{e}")
        
        # 从案例库加载
        case_file = CASE_BANK / "case_bank.json"
        if case_file.exists():
            try:
                data = json.loads(case_file.read_text(encoding="utf-8"))
                items = data.get("cases", []) if isinstance(data, dict) else []
                for item in items:
                    if isinstance(item, dict):
                        viewpoints.append({
                            "type": "案例",
                            "company": item.get("company", ""),
                            "content": item.get("content", ""),
                            "analysis": item.get("analysis", ""),
                            "timestamp": item.get("timestamp", ""),
                        })
            except Exception as e:
                print(f"⚠️ 加载案例库失败：{e}")
        
        return viewpoints
    
    def extract_companies_from_text(self, text: str, known_companies: Set[str]) -> List[str]:
        """从文本中提取公司名"""
        found = []
        for company in known_companies:
            if company in text:
                found.append(company)
        return found
    
    def build_company_network(self) -> Dict[str, Any]:
        """构建公司关系网络"""
        companies = self.load_company_data()
        company_names = set(companies.keys())
        
        # 添加公司节点
        for name, data in companies.items():
            market_data = data.get("market_data", {})
            
            self.nodes.append({
                "id": f"company:{name}",
                "label": name,
                "type": "company",
                "data": {
                    "industry": data.get("industry", "未知"),
                    "current_price": market_data.get("current_price"),
                    "market_cap": market_data.get("market_cap"),
                    "pe_ratio": market_data.get("pe_ratio"),
                },
                "color": self._get_industry_color(data.get("industry", "")),
            })
        
        # 从案例中提取关系
        case_file = CASE_BANK / "case_bank.json"
        if case_file.exists():
            data = json.loads(case_file.read_text(encoding="utf-8"))
            for case in data.get("cases", []):
                company = case.get("company", "")
                content = case.get("content", "") + " " + case.get("analysis", "")
                
                # 提取相关公司
                related_companies = self.extract_companies_from_text(content, company_names)
                
                for related in related_companies:
                    if related != company:
                        # 判断关系类型
                        relation_type = self._infer_relation(content, company, related)
                        
                        self.edges.append({
                            "source": f"company:{company}",
                            "target": f"company:{related}",
                            "type": relation_type,
                            "label": self._relation_label(relation_type),
                        })
        
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "metadata": {
                "total_companies": len([n for n in self.nodes if n["type"] == "company"]),
                "total_relations": len(self.edges),
                "timestamp": datetime.now().isoformat(),
            }
        }
    
    def _get_industry_color(self, industry: str) -> str:
        """根据行业返回颜色"""
        color_map = {
            "白酒": "#C41E3A",
            "新能源": "#2ECC71",
            "科技": "#3498DB",
            "金融": "#F39C12",
            "医药": "#9B59B6",
            "消费": "#E74C3C",
            "汽车": "#1ABC9C",
        }
        for industry_kw, color in color_map.items():
            if industry_kw in industry:
                return color
        return "#95A5A6"  # 默认灰色
    
    def _infer_relation(self, text: str, company1: str, company2: str) -> str:
        """推断公司关系类型"""
        text_lower = text.lower()
        
        if any(kw in text_lower for kw in ["竞争", "对手", " rival"]):
            return "competitor"
        elif any(kw in text_lower for kw in ["供应商", "上游", "supply"]):
            return "supplier"
        elif any(kw in text_lower for kw in ["客户", "下游", "customer"]):
            return "customer"
        elif any(kw in text_lower for kw in ["合作", "伙伴", "partner"]):
            return "partner"
        elif any(kw in text_lower for kw in ["投资", "持股", "invest"]):
            return "investor"
        else:
            return "related"
    
    def _relation_label(self, relation_type: str) -> str:
        """关系标签"""
        labels = {
            "competitor": "竞争对手",
            "supplier": "供应商",
            "customer": "客户",
            "partner": "合作伙伴",
            "investor": "投资",
            "related": "相关",
        }
        return labels.get(relation_type, relation_type)
    
    def build_viewpoint_timeline(self) -> Dict[str, Any]:
        """构建陈小全观点演变时间线"""
        viewpoints = self.load_chenxiaoquan_viewpoints()
        
        # 按主题分组
        topic_viewpoints = defaultdict(list)
        
        for vp in viewpoints:
            # 提取主题
            topic = vp.get("topic", vp.get("context", "通用"))
            
            # 简化主题
            if "白酒" in topic or "茅台" in topic:
                topic = "白酒行业"
            elif "新能源" in topic or "电池" in topic or "汽车" in topic:
                topic = "新能源/汽车"
            elif "科技" in topic or "互联网" in topic:
                topic = "科技行业"
            elif "银行" in topic or "金融" in topic:
                topic = "金融行业"
            
            topic_viewpoints[topic].append({
                "content": vp.get("content", ""),
                "type": vp.get("type", ""),
                "timestamp": vp.get("timestamp", datetime.now().isoformat()),
            })
        
        # 构建时间线节点
        timeline_nodes = []
        for topic, vps in topic_viewpoints.items():
            # 按时间排序
            vps.sort(key=lambda x: x.get("timestamp", ""))
            
            for i, vp in enumerate(vps):
                timeline_nodes.append({
                    "id": f"viewpoint:{topic}:{i}",
                    "label": vp["content"][:50] + "..." if len(vp["content"]) > 50 else vp["content"],
                    "type": "viewpoint",
                    "data": {
                        "topic": topic,
                        "content": vp["content"],
                        "viewpoint_type": vp["type"],
                        "timestamp": vp["timestamp"],
                    },
                    "color": "#E74C3C",  # 观点统一用红色
                })
        
        # 添加主题节点
        for topic in topic_viewpoints.keys():
            timeline_nodes.append({
                "id": f"topic:{topic}",
                "label": topic,
                "type": "topic",
                "data": {"viewpoint_count": len(topic_viewpoints[topic])},
                "color": "#3498DB",
            })
        
        # 构建边 (观点 → 主题)
        timeline_edges = []
        for topic, vps in topic_viewpoints.items():
            for i in range(len(vps)):
                timeline_edges.append({
                    "source": f"viewpoint:{topic}:{i}",
                    "target": f"topic:{topic}",
                    "type": "belongs_to",
                    "label": "属于",
                })
        
        return {
            "nodes": timeline_nodes,
            "edges": timeline_edges,
            "metadata": {
                "total_viewpoints": len(timeline_nodes) - len(topic_viewpoints),
                "total_topics": len(topic_viewpoints),
                "topics": list(topic_viewpoints.keys()),
                "timestamp": datetime.now().isoformat(),
            }
        }


class ObsidianCanvasExporter:
    """Obsidian Canvas 导出器"""
    
    def export(self, graph_data: Dict[str, Any], output_path: Path):
        """导出为 Obsidian Canvas 格式"""
        canvas_data = {
            "nodes": [],
            "edges": [],
        }
        
        # 转换节点
        for i, node in enumerate(graph_data["nodes"]):
            canvas_data["nodes"].append({
                "id": node["id"],
                "x": i * 300 % 2000,  # 简单布局
                "y": i * 150 // 7 * 150,
                "width": 300,
                "height": "auto",
                "color": {"bg": node.get("color", "#E4E4E4")},
                "text": self._format_node_text(node),
            })
        
        # 转换边
        for edge in graph_data["edges"]:
            canvas_data["edges"].append({
                "id": f"edge:{edge['source']}:{edge['target']}",
                "fromNode": edge["source"],
                "fromSide": "right",
                "toNode": edge["target"],
                "toSide": "left",
                "label": edge.get("label", ""),
            })
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(canvas_data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"   📄 已导出：{output_path}")
    
    def _format_node_text(self, node: Dict) -> str:
        """格式化节点文本"""
        lines = [f"**{node['label']}**"]
        
        data = node.get("data", {})
        
        if node["type"] == "company":
            if data.get("industry"):
                lines.append(f"行业：{data['industry']}")
            if data.get("current_price"):
                lines.append(f"价格：{data['current_price']}")
            if data.get("market_cap"):
                lines.append(f"市值：{data['market_cap']}")
        
        elif node["type"] == "viewpoint":
            lines.append(f"主题：{data.get('topic', '')}")
            lines.append(f"类型：{data.get('viewpoint_type', '')}")
            if data.get("timestamp"):
                lines.append(f"时间：{data['timestamp'][:10]}")
        
        elif node["type"] == "topic":
            lines.append(f"观点数：{data.get('viewpoint_count', 0)}")
        
        return "\n".join(lines)


class MermaidExporter:
    """Mermaid 图表导出器"""
    
    def export_network(self, graph_data: Dict[str, Any], output_path: Path):
        """导出为公司网络图 (Mermaid 格式)"""
        lines = ["graph TD"]
        
        # 添加节点
        for node in graph_data["nodes"]:
            node_id = node["id"].replace(":", "_").replace(" ", "_")
            label = node["label"]
            color = node.get("color", "#E4E4E4")
            lines.append(f'    {node_id}["{label}"]')
            lines.append(f'    style {node_id} fill:{color},stroke:#333,stroke-width:2px')
        
        # 添加边
        for edge in graph_data["edges"]:
            source = edge["source"].replace(":", "_").replace(" ", "_")
            target = edge["target"].replace(":", "_").replace(" ", "_")
            label = edge.get("label", "")
            lines.append(f'    {source} -- "{label}" --> {target}')
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"   📄 已导出：{output_path}")
    
    def export_timeline(self, timeline_data: Dict[str, Any], output_path: Path):
        """导出为时间线图 (Mermaid 格式)"""
        lines = ["timeline"]
        lines.append("    title 陈小全观点演变时间线")
        
        # 按主题分组
        topic_viewpoints = defaultdict(list)
        for node in timeline_data["nodes"]:
            if node["type"] == "viewpoint":
                topic = node["data"].get("topic", "其他")
                timestamp = node["data"].get("timestamp", "")[:10]
                content = node["label"]
                topic_viewpoints[topic].append((timestamp, content))
        
        for topic, vps in topic_viewpoints.items():
            lines.append(f"    section {topic}")
            vps.sort()
            for timestamp, content in vps[:10]:  # 每个主题最多 10 个观点
                lines.append(f"        {timestamp} : {content}")
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"   📄 已导出：{output_path}")


def main():
    """命令行入口"""
    print("🕸️ 知识图谱可视化系统\n")
    
    builder = KnowledgeGraphBuilder()
    
    # 1. 构建公司网络
    print("🏢 构建公司关系网络...")
    company_network = builder.build_company_network()
    print(f"   ✓ 公司节点：{company_network['metadata']['total_companies']}")
    print(f"   ✓ 关系边：{company_network['metadata']['total_relations']}")
    
    # 2. 构建观点时间线
    print("\n📅 构建陈小全观点时间线...")
    timeline = builder.build_viewpoint_timeline()
    print(f"   ✓ 观点数：{timeline['metadata']['total_viewpoints']}")
    print(f"   ✓ 主题数：{timeline['metadata']['total_topics']}")
    print(f"   主题：{', '.join(timeline['metadata']['topics'][:5])}")
    
    # 3. 导出
    output_dir = KNOWLEDGE_GRAPH_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("\n📊 导出可视化文件...")
    
    # Obsidian Canvas
    canvas_exporter = ObsidianCanvasExporter()
    canvas_exporter.export(company_network, output_dir / "公司关系网.canvas")
    canvas_exporter.export(timeline, output_dir / "陈小全观点时间线.canvas")
    
    # Mermaid
    mermaid_exporter = MermaidExporter()
    mermaid_exporter.export_network(company_network, output_dir / "公司关系网.md")
    mermaid_exporter.export_timeline(timeline, output_dir / "陈小全观点时间线.md")
    
    # JSON 原始数据
    company_network_json = output_dir / "公司关系网.json"
    company_network_json.write_text(json.dumps(company_network, ensure_ascii=False, indent=2), encoding="utf-8")
    
    timeline_json = output_dir / "陈小全观点时间线.json"
    timeline_json.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    
    print(f"\n✅ 知识图谱构建完成")
    print(f"   输出目录：{output_dir.relative_to(OUTPUT_ROOT)}")
    print(f"\n💡 使用方式:")
    print(f"   1. 在 Obsidian 中打开 .canvas 文件查看交互式图谱")
    print(f"   2. 在支持 Mermaid 的编辑器中查看 .md 文件")
    print(f"   3. 用 JSON 文件进行二次开发")


if __name__ == "__main__":
    main()
