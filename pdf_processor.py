#!/usr/bin/env python3
"""
PDF订单处理器（模块化版本）
专门处理PDF订单文件的解析和商品提取
"""

import pdfplumber
import re
from typing import List, Dict
from utils import clean_text, validate_date_format, extract_customer_info, print_debug_info
from bge_matcher import process_items_with_bge_matching


def extract_pdf_content(pdf_path: str) -> Dict:
    """从PDF文件提取订单信息"""
    print(f"📖 正在解析PDF文件: {pdf_path}")
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            full_text = ""
            tables_data = []
            
            for page_num, page in enumerate(pdf.pages):
                # 提取页面文本
                text = page.extract_text()
                if text:
                    full_text += f"=== 第{page_num + 1}页 ===\n{text}\n\n"
                
                # 提取表格数据
                tables = page.extract_tables()
                for table_idx, table in enumerate(tables):
                    if table:
                        tables_data.append({
                            'page': page_num + 1,
                            'table_index': table_idx + 1,
                            'data': table
                        })
            
            # 解析关键信息
            order_info = parse_pdf_order_info(full_text, tables_data)
            
            print(f"PDF解析完成，找到 {len(tables_data)} 个表格")
            
            result = {
                'full_text': full_text,
                'tables': tables_data,
                'order_info': order_info
            }
            
            print_debug_info("extract_pdf_content", result, f"PDF文件: {pdf_path}")
            return result
            
    except Exception as e:
        print(f"PDF解析失败: {e}")
        error_result = {
            'full_text': '',
            'tables': [],
            'order_info': {},
            'error': str(e)
        }
        
        print_debug_info("extract_pdf_content", error_result, f"错误: {e}")
        return error_result


def parse_pdf_order_info(full_text: str, tables_data: List[Dict]) -> Dict:
    """解析PDF订单关键信息：日期、客户代号中文姓名等"""
    
    # 1. 提取订单日期
    order_date = None
    date_patterns = [
        r'订单日期[：:]\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2})',
        r'日期[：:]\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2})',
        r'(\d{4}[-/]\d{1,2}[-/]\d{1,2})',
        r'(\d{4}\.\d{1,2}\.\d{1,2})'
    ]
    
    for pattern in date_patterns:
        match = re.search(pattern, full_text)
        if match:
            order_date = validate_date_format(match.group(1))
            break
    
    # 2. 提取客户信息
    customer_info = extract_customer_info(full_text)
    
    # 3. 从表格中提取订单商品
    order_items = []
    for table_info in tables_data:
        table = table_info['data']
        if not table or len(table) < 2:  # 至少要有标题行和数据行
            continue
        
        # 查找包含商品信息的表格
        header = table[0] if table[0] else []
        if any(keyword in str(cell).lower() if cell else '' 
               for cell in header 
               for keyword in ['品名', '商品', '产品', '名称', '数量', '单位']):
            
            # 解析表格数据
            for row_idx, row in enumerate(table[1:], 1):  # 跳过标题行
                if row and any(cell for cell in row):  # 确保行不为空
                    item = extract_item_from_table_row(header, row)
                    if item:
                        order_items.append(item)
    
    # 4. 如果没有从表格中找到商品，则尝试从文本中解析
    if not order_items:
        text_items = extract_items_from_pdf_text(full_text)
        order_items.extend(text_items)
    
    order_info = {
        'order_date': order_date,
        'customer_name': customer_info['customer_name'],
        'customer_code': customer_info['customer_code'],
        'order_items': order_items
    }
    
    print_debug_info("parse_pdf_order_info", order_info, f"订单项目数: {len(order_items)}")
    return order_info


def extract_items_from_pdf_text(full_text: str) -> List[Dict]:
    """从PDF文本中提取商品信息（当表格解析失败时使用）"""
    items = []
    
    # 查找商品行的模式
    item_patterns = [
        # 模式1: 序号 品号 品名 数量 单位 单价 小计
        r'(\d{3})\s+([A-Z]\d{6})\s+([^\d]+?)\s+(\d+)\s+([\u4e00-\u9fff\w]+)\s+\d+\s+\d+',
        # 模式2: 序号 品名 数量 单位 单价 小计
        r'(\d+)\s+([A-Z]\d{6})\s+([^\d]+?)\s+(\d+)\s+([\u4e00-\u9fff\w]+)\s+\d+\s+\d+',
        # 模式3: 更灵活的匹配
        r'(?:\d+\s+)?(?:[A-Z]\d{6}\s+)?([^\d\n]+?)\s+(\d+)\s+([\u4e00-\u9fff\w]+)(?:\s+\d+)*'
    ]
    
    for pattern in item_patterns:
        matches = re.findall(pattern, full_text)
        for match in matches:
            if len(match) >= 3:
                # 根据匹配组数确定字段映射
                if len(match) >= 5:  # 包含序号和品号
                    product_name = clean_text(match[2])
                    quantity = match[3].strip()
                    unit = match[4].strip()
                elif len(match) >= 3:  # 基础匹配
                    product_name = clean_text(match[0])
                    quantity = match[1].strip()
                    unit = match[2].strip()
                else:
                    continue
                
                # 清理品名，移除括号内容如果它重复了单位信息
                if f'({unit})' in product_name:
                    product_name = product_name.replace(f'({unit})', '').strip()
                
                # 验证提取的数据质量
                if (product_name and len(product_name) > 1 and 
                    quantity and quantity.isdigit() and 
                    unit and len(unit) <= 5):  # 单位通常很短
                    
                    items.append({
                        'product_name': product_name,
                        'quantity': quantity,
                        'unit': unit,
                        'full_row': list(match)
                    })
        
        # 如果找到了商品，就使用第一个成功的模式
        if items:
            print(f"从文本中提取到 {len(items)} 个商品（使用模式: {pattern[:50]}...）")
            break
    
    print_debug_info("extract_items_from_pdf_text", items, f"提取项目数: {len(items)}")
    return items


def extract_item_from_table_row(header: List, row: List) -> Dict:
    """从表格行中提取商品信息"""
    if not header or not row:
        return {}
    
    item = {
        'product_name': '',
        'quantity': '',
        'unit': '',
        'full_row': [str(cell) if cell else '' for cell in row]
    }
    
    # 查找品名、数量、单位列的索引
    name_indices = []
    quantity_indices = []
    unit_indices = []
    
    for i, cell in enumerate(header):
        if not cell:
            continue
        cell_str = str(cell).lower()
        
        if any(keyword in cell_str for keyword in ['品名', '商品', '产品', '名称', '品項']):
            name_indices.append(i)
        elif any(keyword in cell_str for keyword in ['数量', '數量', 'qty', 'quantity']):
            quantity_indices.append(i)
        elif any(keyword in cell_str for keyword in ['单位', '單位', 'unit']):
            unit_indices.append(i)
    
    # 提取数据
    if name_indices and len(row) > name_indices[0]:
        item['product_name'] = clean_text(str(row[name_indices[0]])) if row[name_indices[0]] else ''
    
    if quantity_indices and len(row) > quantity_indices[0]:
        item['quantity'] = str(row[quantity_indices[0]]).strip() if row[quantity_indices[0]] else ''
    
    if unit_indices and len(row) > unit_indices[0]:
        item['unit'] = str(row[unit_indices[0]]).strip() if row[unit_indices[0]] else ''
    
    # 如果没有找到明确的列，尝试从完整行中推断
    if not item['product_name']:
        # 查找包含中文的单元格作为品名
        for cell in row:
            if cell and re.search(r'[\u4e00-\u9fff]', str(cell)):
                item['product_name'] = clean_text(str(cell))
                break
    
    return item if item['product_name'] else {}


def process_pdf_with_bge_rag(pdf_path: str, embedding_db, top_k: int = 5) -> List[Dict]:
    """处理PDF文件并使用BGE-RAG匹配标准名称（模块化版本）"""
    
    # 1. 解析PDF内容
    pdf_content = extract_pdf_content(pdf_path)
    
    if 'error' in pdf_content:
        error_result = [{"error": f"PDF解析失败: {pdf_content['error']}"}]
        print_debug_info("process_pdf_with_bge_rag", error_result, f"PDF解析错误: {pdf_path}")
        return error_result
    
    order_info = pdf_content['order_info']
    order_items = order_info.get('order_items', [])
    
    if not order_items:
        no_items_result = [{"error": "PDF中未找到订单商品数据"}]
        print_debug_info("process_pdf_with_bge_rag", no_items_result, f"无商品数据: {pdf_path}")
        return no_items_result
    
    # 2. 使用BGE匹配器处理（复用模块化功能）
    matched_results = process_items_with_bge_matching(
        order_items, embedding_db,
        source_type='pdf',
        model_used='PDF解析',
        order_info=order_info,
        top_k=top_k
    )
    
    print_debug_info("process_pdf_with_bge_rag", matched_results, f"PDF处理完成: {pdf_path}")
    return matched_results


if __name__ == "__main__":
    # 测试代码
    print("PDF订单处理器（模块化版本）测试")
    print("注意：这只是测试模块，请在主程序中调用相关函数")