#!/usr/bin/env python3
"""
JSON导出模块
负责将识别结果导出为JSON格式
"""

import json
import os
import re
from datetime import datetime
from typing import Dict, List, Optional
from config import database_config, json_config


class JSONExporter:
    """JSON导出处理器"""
    
    def __init__(self):
        self.output_directory = json_config.output_directory
        self.ensure_output_directory()
        
    def ensure_output_directory(self):
        """确保输出目录存在"""
        if not os.path.exists(self.output_directory):
            os.makedirs(self.output_directory)
            print(f"创建输出目录: {self.output_directory}")
    
    def export_recognition_results(self, all_results: Dict, output_filename: str = None) -> bool:
        """导出识别结果为JSON文件"""
        
        try:
            # 生成文件名
            if output_filename is None:
                if json_config.use_timestamp:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    output_filename = f"{json_config.filename_prefix}_{timestamp}.json"
                else:
                    output_filename = f"{json_config.filename_prefix}.json"
            
            output_path = os.path.join(self.output_directory, output_filename)
            
            # 转换数据格式
            json_data = self.convert_results_to_json_format(all_results)
            
            # 保存JSON文件
            indent = 2 if json_config.pretty_print else None
            with open(output_path, 'w', encoding=json_config.encoding) as f:
                json.dump(json_data, f, ensure_ascii=False, indent=indent)
            
            print(f"JSON结果已保存到: {output_path}")
            print(f"导出了 1 个订单，总计 {len(json_data['items'])} 个商品项")
            
            return True
            
        except Exception as e:
            print(f"JSON导出失败: {e}")
            return False
    
    def convert_results_to_json_format(self, all_results: Dict) -> Dict:
        """将all_results转换为用户指定的JSON格式"""
        
        # 收集所有成功匹配的商品项
        all_items = []
        customer_name = ""
        order_date = ""
        
        for file_name, results in all_results.items():
            # 跳过错误结果
            if isinstance(results, str) or (len(results) == 1 and 'error' in results[0]):
                print(f"跳过错误结果：{file_name}")
                continue
            
            # 提取订单基本信息（使用第一个有效结果的信息）
            if not customer_name and results:
                first_item = results[0]
                customer_name = first_item.get('customer_name', '')
                order_date = first_item.get('order_date', '')
            
            # 添加商品项（只包含成功匹配的项目）
            for item in results:
                if item.get('standard_name') != '未知':
                    # 处理数量，尝试转换为数字
                    quantity_str = item.get('quantity', '1')
                    try:
                        # 提取数字，处理如"2台"、"3个"等格式
                        import re
                        quantity_match = re.search(r'(\d+)', str(quantity_str))
                        quantity = int(quantity_match.group(1)) if quantity_match else 1
                    except:
                        quantity = 1
                    
                    product_item = {
                        "product_id": item.get('code', ''),
                        "matched_name": item.get('standard_name', ''),
                        "original_input": item.get('recognized_name', ''),
                        "quantity": quantity,
                        "match_score": round(float(item.get('match_score', 0.0)), 2),
                        "file_name": file_name
                    }
                    all_items.append(product_item)
        
        # 如果没有客户信息，使用默认值
        if not customer_name:
            customer_name = "Unknown Customer"
        
        # 如果没有订单日期，使用今天日期
        if not order_date:
            order_date = datetime.now().strftime('%Y-%m-%d')
        
        # 确定订单状态
        status = "completed" if all_items else "no_items_matched"
        
        # 构建最终JSON格式
        final_order = {
            "customer_name": customer_name,
            "order_date": order_date,
            "items": all_items,
            "status": status
        }
        
        return final_order
    
    def export_single_order_json(self, results: List[Dict], customer_name: str, order_date: str, 
                                output_filename: str = None) -> bool:
        """导出单个订单的JSON格式（用户指定的简化格式）"""
        
        try:
            # 生成文件名
            if output_filename is None:
                safe_customer = customer_name.replace(' ', '_').replace('/', '_')
                output_filename = f"order_{safe_customer}_{order_date}.json"
            
            output_path = os.path.join(self.output_directory, output_filename)
            
            # 构建简化的JSON格式
            items = []
            for item in results:
                if item.get('standard_name') != '未知':
                    # 处理数量，尝试转换为数字
                    quantity_str = item.get('quantity', '1')
                    try:
                        # 提取数字，处理如"2台"、"3个"等格式
                        quantity_match = re.search(r'(\d+)', str(quantity_str))
                        quantity = int(quantity_match.group(1)) if quantity_match else 1
                    except:
                        quantity = 1
                    
                    product_item = {
                        "product_id": item.get('code', ''),
                        "matched_name": item.get('standard_name', ''),
                        "original_input": item.get('recognized_name', ''),
                        "quantity": quantity,
                        "match_score": round(float(item.get('match_score', 0.0)), 2),
                        "file_name": item.get('file_name', '')
                    }
                    items.append(product_item)
            
            json_data = {
                "customer_name": customer_name,
                "order_date": order_date,
                "items": items,
                "status": "completed" if items else "no_items_matched"
            }
            
            # 保存JSON文件
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
            
            print(f"单个订单JSON已保存到: {output_path}")
            print(f"包含 {len(items)} 个商品项")
            
            return True
            
        except Exception as e:
            print(f"单个订单JSON导出失败: {e}")
            return False
    
    def export_summary_json(self, all_results: Dict, output_filename: str = None) -> bool:
        """导出处理总结JSON"""
        
        try:
            # 生成文件名
            if output_filename is None:
                if json_config.use_timestamp:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    output_filename = f"{json_config.summary_filename_prefix}_{timestamp}.json"
                else:
                    output_filename = f"{json_config.summary_filename_prefix}.json"
            
            output_path = os.path.join(self.output_directory, output_filename)
            
            # 统计信息
            total_files = len(all_results)
            total_items = 0
            successful_items = 0
            failed_files = 0
            
            file_details = []
            
            for file_name, results in all_results.items():
                file_info = {
                    "file_name": file_name,
                    "source_type": "pdf" if file_name.endswith('.pdf') 
                                  else ("email" if file_name.startswith('email_') else "image"),
                    "status": "success",
                    "item_count": 0,
                    "matched_count": 0
                }
                
                if isinstance(results, str) or (len(results) == 1 and 'error' in results[0]):
                    file_info["status"] = "failed"
                    file_info["error"] = results if isinstance(results, str) else results[0].get('error', '')
                    failed_files += 1
                else:
                    file_info["item_count"] = len(results)
                    total_items += len(results)
                    
                    matched_count = sum(1 for item in results if item.get('standard_name') != '未知')
                    file_info["matched_count"] = matched_count
                    successful_items += matched_count
                
                file_details.append(file_info)
            
            summary_data = {
                "processing_timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "summary": {
                    "total_files": total_files,
                    "successful_files": total_files - failed_files,
                    "failed_files": failed_files,
                    "total_items": total_items,
                    "successfully_matched_items": successful_items,
                    "match_rate": round(successful_items / total_items * 100, 2) if total_items > 0 else 0
                },
                "file_details": file_details
            }
            
            # 保存JSON文件
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(summary_data, f, ensure_ascii=False, indent=2)
            
            print(f"处理总结JSON已保存到: {output_path}")
            print(f"处理了 {total_files} 个文件，成功匹配 {successful_items}/{total_items} 个项目")
            
            return True
            
        except Exception as e:
            print(f"处理总结JSON导出失败: {e}")
            return False


# 全局JSON导出器实例
json_exporter = JSONExporter()


if __name__ == "__main__":
    # 测试代码
    print("JSON导出器测试")
    print("注意：这只是测试模块，请在主程序中调用相关函数")
