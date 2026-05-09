#!/usr/bin/env python3
"""
将 Markdown 报告转换为 PDF
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os

# 注册中文字体（使用 macOS 系统字体）
font_paths = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/Supplemental/PingFang.ttc",
]

for font_path in font_paths:
    if os.path.exists(font_path):
        try:
            pdfmetrics.registerFont(pdfmetrics.Font('Chinese', 'PingFang', font_path))
            break
        except:
            continue

# 读取 Markdown 文件
def read_markdown(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return f.read()

# 简单的 Markdown 转 PDF 内容
def markdown_to_pdf_content(md_text, styles):
    lines = md_text.split('\n')
    content = []
    
    for line in lines:
        # 跳过空行
        if not line.strip():
            content.append(Spacer(1, 0.2*inch))
            continue
        
        # 处理标题
        if line.startswith('# '):
            content.append(Paragraph(line[2:], styles['Heading1']))
            content.append(Spacer(1, 0.3*inch))
        elif line.startswith('## '):
            content.append(Paragraph(line[2:], styles['Heading2']))
            content.append(Spacer(1, 0.2*inch))
        elif line.startswith('### '):
            content.append(Paragraph(line[2:], styles['Heading3']))
            content.append(Spacer(1, 0.1*inch))
        # 处理列表
        elif line.startswith('- ') or line.startswith('* '):
            content.append(Paragraph(f"• {line[2:]}", styles['Normal']))
        # 处理普通段落
        else:
            # 清理 Markdown 符号
            clean_line = line.replace('**', '').replace('*', '').replace('`', '')
            if clean_line.strip():
                content.append(Paragraph(clean_line, styles['Normal']))
    
    return content

def create_pdf(md_file, pdf_file):
    # 创建文档
    doc = SimpleDocTemplate(
        pdf_file,
        pagesize=A4,
        rightMargin=0.7*inch,
        leftMargin=0.7*inch,
        topMargin=0.7*inch,
        bottomMargin=0.7*inch
    )
    
    # 读取 Markdown
    md_content = read_markdown(md_file)
    
    # 创建样式
    styles = getSampleStyleSheet()
    
    # 添加中文字体支持（如果注册成功）
    try:
        styles['Heading1'].fontName = 'Chinese'
        styles['Heading2'].fontName = 'Chinese'
        styles['Heading3'].fontName = 'Chinese'
        styles['Normal'].fontName = 'Chinese'
    except:
        print("⚠️  中文字体注册失败，PDF 可能无法正确显示中文")
        print("   建议手动打印 Markdown 文件为 PDF")
    
    # 自定义样式
    styles.add(ParagraphStyle(
        name='ChineseNormal',
        parent=styles['Normal'],
        fontSize=11,
        leading=16,
        spaceAfter=12
    ))
    
    # 生成内容
    content = markdown_to_pdf_content(md_content, styles)
    
    # 构建 PDF
    doc.build(content)
    print(f"✓ PDF 已生成：{pdf_file}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("用法：python3 generate_pdf.py <input.md> <output.pdf>")
        sys.exit(1)
    
    create_pdf(sys.argv[1], sys.argv[2])
