#!/usr/bin/env python3
"""
工具函数模块
包含通用的工具函数和辅助功能
"""

import os
import re
from typing import List, Dict, Optional
from datetime import datetime


def clean_text(text: str) -> str:
    """清理文本，移除多余空格和特殊字符"""
    if not text:
        return ""
    
    # 移除多余空格
    text = re.sub(r'\s+', ' ', text.strip())
    
    # 移除特殊符号（保留中文字符、英文字母、数字）
    text = re.sub(r'[^\u4e00-\u9fff\w\s/\\()（）-]', '', text)
    
    return text.strip()


def extract_numbers_from_text(text: str) -> List[str]:
    """从文本中提取所有数字"""
    if not text:
        return []
    
    numbers = re.findall(r'\d+(?:\.\d+)?', text)
    return numbers


def extract_chinese_text(text: str) -> List[str]:
    """从文本中提取中文文本"""
    if not text:
        return []
    
    chinese_texts = re.findall(r'[\u4e00-\u9fff]+', text)
    return chinese_texts


def validate_date_format(date_str: str) -> Optional[str]:
    """验证并标准化日期格式"""
    if not date_str:
        return None
    
    # 支持的日期格式
    date_patterns = [
        (r'(\d{4})-(\d{1,2})-(\d{1,2})', '%Y-%m-%d'),
        (r'(\d{4})/(\d{1,2})/(\d{1,2})', '%Y/%m/%d'),
        (r'(\d{4})\.(\d{1,2})\.(\d{1,2})', '%Y.%m.%d'),
        (r'(\d{4})(\d{2})(\d{2})', '%Y%m%d')
    ]
    
    for pattern, format_str in date_patterns:
        match = re.search(pattern, date_str)
        if match:
            try:
                if len(match.groups()) == 3:
                    year, month, day = match.groups()
                    date_obj = datetime(int(year), int(month), int(day))
                    return date_obj.strftime('%Y-%m-%d')
                elif len(match.groups()) == 1:  # YYYYMMDD格式
                    date_obj = datetime.strptime(match.group(1), '%Y%m%d')
                    return date_obj.strftime('%Y-%m-%d')
            except ValueError:
                continue
    
    return None


def extract_customer_info(text: str) -> Dict[str, str]:
    """从文本中提取客户信息"""
    customer_info = {
        'customer_code': '',
        'customer_name': ''
    }
    
    # 客户信息提取模式
    customer_patterns = [
        r'客户[代代码號号][：:]\s*([A-Z0-9]+)\s*\(([^)]+)\)',
        r'客戶代號[：:]\s*(\w+)\s*\(([^)]+)\)',
        r'客户[：:]\s*([^\s\n]*[\u4e00-\u9fff]+[^\s\n]*)',
        r'([A-Z]{2,}\d+)\s*\(([^)]+)\)',
        r'客户名[称稱][：:]\s*([^\s\n]*[\u4e00-\u9fff]+[^\s\n]*)'
    ]
    
    for pattern in customer_patterns:
        match = re.search(pattern, text)
        if match:
            if len(match.groups()) >= 2:
                customer_info['customer_code'] = match.group(1).strip()
                customer_info['customer_name'] = match.group(2).strip()
            else:
                customer_info['customer_name'] = match.group(1).strip()
            break
    
    return customer_info


def format_quantity_unit(quantity: str, unit: str) -> str:
    """格式化数量和单位"""
    if not quantity and not unit:
        return ""
    
    quantity = quantity.strip() if quantity else ""
    unit = unit.strip() if unit else ""
    
    return f"{quantity}{unit}"


def validate_product_item(item: Dict) -> bool:
    """验证商品项目数据的完整性"""
    required_fields = ['product_name', 'quantity', 'unit']
    
    for field in required_fields:
        if field not in item or not item[field]:
            return False
    
    # 检查产品名称是否包含中文
    product_name = item['product_name']
    if not re.search(r'[\u4e00-\u9fff]', product_name):
        return False
    
    # 检查数量是否为数字
    quantity = item['quantity']
    if not re.search(r'\d', quantity):
        return False
    
    return True


def merge_duplicate_items(items: List[Dict]) -> List[Dict]:
    """合并重复的商品项目"""
    merged_items = {}
    
    for item in items:
        product_name = item.get('product_name', '')
        unit = item.get('unit', '')
        
        # 使用产品名称和单位作为唯一标识
        key = f"{product_name}_{unit}"
        
        if key in merged_items:
            # 合并数量
            existing_qty = merged_items[key].get('quantity', '0')
            current_qty = item.get('quantity', '0')
            
            try:
                total_qty = float(existing_qty) + float(current_qty)
                merged_items[key]['quantity'] = str(int(total_qty) if total_qty.is_integer() else total_qty)
            except ValueError:
                # 如果无法转换为数字，保持原样
                merged_items[key]['quantity'] = f"{existing_qty}+{current_qty}"
        else:
            merged_items[key] = item.copy()
    
    return list(merged_items.values())


def calculate_processing_stats(all_results: Dict) -> Dict:
    """计算处理统计信息"""
    stats = {
        'total_sources': len(all_results),
        'total_items': 0,
        'successful_items': 0,
        'failed_items': 0,
        'by_source_type': {
            'pdf': {'count': 0, 'items': 0},
            'image': {'count': 0, 'items': 0},
            'email': {'count': 0, 'items': 0}
        }
    }
    
    for source_name, results in all_results.items():
        # 判断来源类型
        if source_name.lower().endswith('.pdf'):
            source_type = 'pdf'
        elif source_name.lower().startswith('email_'):
            source_type = 'email'
        else:
            source_type = 'image'
        
        stats['by_source_type'][source_type]['count'] += 1
        
        if isinstance(results, str):
            stats['failed_items'] += 1
        elif isinstance(results, list):
            if len(results) == 1 and 'error' in results[0]:
                stats['failed_items'] += 1
            else:
                item_count = len(results)
                stats['total_items'] += item_count
                stats['successful_items'] += item_count
                stats['by_source_type'][source_type]['items'] += item_count
    
    return stats


def generate_processing_summary(stats: Dict) -> str:
    """生成处理摘要报告"""
    summary = []
    summary.append("处理摘要报告")
    summary.append("=" * 50)
    
    summary.append(f"总处理来源: {stats['total_sources']} 个")
    summary.append(f"总识别项目: {stats['total_items']} 个")
    summary.append(f"成功项目: {stats['successful_items']} 个")
    summary.append(f"失败项目: {stats['failed_items']} 个")
    
    if stats['total_items'] > 0:
        success_rate = (stats['successful_items'] / stats['total_items']) * 100
        summary.append(f"成功率: {success_rate:.1f}%")
    
    summary.append("\n按来源类型统计:")
    for source_type, info in stats['by_source_type'].items():
        if info['count'] > 0:
            summary.append(f"  {source_type}: {info['count']}个来源, {info['items']}个项目")
    
    return "\n".join(summary)


def log_function_call(func_name: str, args: List = None, kwargs: Dict = None, result = None):
    """记录函数调用日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    log_entry = f"[{timestamp}] {func_name} 调用"
    
    if args:
        log_entry += f" | 参数: {args}"
    
    if kwargs:
        log_entry += f" | 关键字参数: {kwargs}"
    
    if result is not None:
        result_type = type(result).__name__
        if isinstance(result, (list, dict)):
            result_size = len(result)
            log_entry += f" | 返回: {result_type}(长度={result_size})"
        else:
            log_entry += f" | 返回: {result_type}"
    
    print(log_entry)


def print_debug_info(func_name: str, raw_value, description: str = ""):
    """打印调试信息"""
    # # print(f"{func_name} 原始返回值:")
    # # print(f"   类型: {type(raw_value)}")
    
    if isinstance(raw_value, (list, dict, str)):
        pass
        # # print(f"   长度: {len(raw_value)}")
    
    if isinstance(raw_value, list) and raw_value:
        # # print(f"   第一个元素: {raw_value[0]}")
        if len(raw_value) > 1:
            print(f"   最后一个元素: {raw_value[-1]}")
    elif isinstance(raw_value, dict) and raw_value:
        print(f"   键: {list(raw_value.keys())}")
    elif isinstance(raw_value, str):
        preview = raw_value[:200] + "..." if len(raw_value) > 200 else raw_value
        print(f"   内容预览: {preview}")
    
    if description:
        print(f"   描述: {description}")


def safe_get_nested_value(data: Dict, keys: List[str], default=None):
    """安全获取嵌套字典的值"""
    current = data
    
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return default
    
    return current


def ensure_directory_exists(directory_path: str) -> bool:
    """确保目录存在，如果不存在则创建"""
    try:
        if not os.path.exists(directory_path):
            os.makedirs(directory_path, exist_ok=True)
            print(f"创建目录: {directory_path}")
        return True
    except Exception as e:
        print(f"创建目录失败: {e}")
        return False


if __name__ == "__main__":
    # 测试代码
    print("工具函数模块测试")
    
    # 测试日期验证
    test_dates = ["2025-03-29", "2025/3/29", "20250329", "2025.03.29"]
    for date_str in test_dates:
        validated = validate_date_format(date_str)
        print(f"日期 '{date_str}' -> '{validated}'")
    
    # 测试客户信息提取
    test_text = "客户代号: ABC123 (张三丰) 订单日期: 2025-03-29"
    customer_info = extract_customer_info(test_text)
    print(f"客户信息: {customer_info}")
    
    print("注意：这只是测试模块，请在主程序中调用相关函数")
