#!/usr/bin/env python3
"""
主程序模块
整合所有功能模块，提供统一的处理入口
"""

import os
from typing import Dict, List
from datetime import datetime

# 导入各功能模块
from config import model_config, email_config, bge_config, json_config
from file_detector import detect_all_files, check_file_exists
from image_processor import process_multiple_images
from pdf_processor import process_pdf_with_bge_rag
from email_processor import process_email_with_bge_rag
from bge_matcher import initialize_bge_database, process_items_with_bge_matching
from mysql_handler import mysql_handler
from json_exporter import json_exporter


class OrderRecognitionSystem:
    """订单识别系统主控制器"""
    
    def __init__(self):
        self.embedding_db = None
        self.all_results = {}
        
    def initialize_system(self, force_rebuild_bge: bool = False):
        """初始化系统"""
        print("基于BGE-M3的智能订单识别系统")
        print("="*80)
        
        # 初始化BGE向量数据库
        print("🧠 初始化BGE-M3向量数据库...")
        self.embedding_db = initialize_bge_database(force_rebuild_bge)
        
        # # print(f"initialize_system 原始返回值:")
        print(f"   embedding_db类型: {type(self.embedding_db)}")
        print(f"   embedding_db对象: {self.embedding_db}")
        
    def detect_processing_targets(self) -> Dict:
        """检测处理目标"""
        print("\n检测处理目标...")
        
        # 检测文件
        file_detection = detect_all_files()
        
        # 检测邮件处理需求
        email_enabled = True  # 默认启用邮件处理
        
        processing_targets = {
            'files': file_detection,
            'email_enabled': email_enabled,
            'total_sources': len(file_detection['pdf_files']) + len(file_detection['image_files']) + (1 if email_enabled else 0)
        }
        
        sources = []
        if file_detection['total_files'] > 0:
            sources.append(f"{file_detection['total_files']} 个文件")
        if email_enabled:
            sources.append("邮件订单")
        
        if sources:
            print(f"将处理: {', '.join(sources)}")
        else:
            print("未检测到处理目标")
        
        # # print(f"detect_processing_targets 原始返回值:")
        # # print(f"   类型: {type(processing_targets)}")
        # # print(f"   内容: {processing_targets}")
        
        return processing_targets
    
    def process_pdf_files(self, pdf_files: List[str]) -> Dict[str, List[Dict]]:
        """处理PDF文件"""
        
        if not pdf_files:
            return {}
        
        print(f"\n开始处理 {len(pdf_files)} 个PDF文件...")
        
        pdf_results = {}
        
        for pdf_path in pdf_files:
            if not check_file_exists(pdf_path):
                print(f"PDF文件不存在，跳过: {pdf_path}")
                continue
                
            print(f"\n📖 处理PDF：{pdf_path}")
            try:
                results = process_pdf_with_bge_rag(pdf_path, self.embedding_db, top_k=5)
                pdf_results[pdf_path] = results
                
                if results and not (len(results) == 1 and 'error' in results[0]):
                    print(f"成功解析 {len(results)} 个商品项目")
                else:
                    error_msg = results[0].get('error', '未知错误') if results else '无结果'
                    print(f"解析失败: {error_msg}")
                    
            except Exception as e:
                print(f"处理PDF {pdf_path} 失败：{e}")
                pdf_results[pdf_path] = [{"error": f"处理失败：{e}"}]
        
        # # print(f"process_pdf_files 原始返回值:")
        # # print(f"   类型: {type(pdf_results)}")
        print(f"   文件数量: {len(pdf_results)}")
        print(f"   文件列表: {list(pdf_results.keys())}")
        
        return pdf_results
    
    def process_image_files(self, image_files: List[str]) -> Dict[str, List[Dict]]:
        """处理图片文件"""
        
        if not image_files:
            return {}
        
        print(f"\n📷 开始处理 {len(image_files)} 张图片文件...")
        
        # 使用图片处理器批量处理
        image_results = process_multiple_images(image_files, model_config.default_model)
        
        # 使用BGE匹配器处理识别结果
        final_results = {}
        
        for image_path, parsed_items in image_results.items():
            if parsed_items and not (len(parsed_items) == 1 and 'error' in parsed_items[0]):
                # 使用BGE匹配
                matched_results = process_items_with_bge_matching(
                    parsed_items, self.embedding_db, 
                    source_type='image', 
                    model_used=model_config.default_model
                )
                final_results[image_path] = matched_results
                print(f"{image_path}: BGE匹配完成，{len(matched_results)} 个项目")
            else:
                final_results[image_path] = parsed_items
                print(f"{image_path}: 识别失败")
        
        # # print(f"process_image_files 原始返回值:")
        # # print(f"   类型: {type(final_results)}")
        print(f"   文件数量: {len(final_results)}")
        print(f"   文件列表: {list(final_results.keys())}")
        
        return final_results
    
    def process_email_orders(self) -> Dict[str, List[Dict]]:
        """处理邮件订单"""
        
        print(f"\n开始处理邮件订单...")
        
        # 使用默认邮箱配置
        email_conf = email_config.default_config
        email_address = email_conf["email"]
        password = email_conf["password"]
        
        # 使用今天的日期
        today_date = datetime.now().strftime("%Y%m%d")
        
        print(f"邮件处理配置:")
        print(f"   邮箱: {email_address}")
        print(f"   搜索日期: {today_date}")
        print(f"   搜索标题: {today_date}銷售訂單")
        
        email_results = {}
        
        if not password:
            print("邮箱密码未配置，跳过邮件处理")
            return {}
        
        try:
            email_key = f"email_{today_date}銷售訂單"
            results = process_email_with_bge_rag(
                email_address, password, self.embedding_db, 
                email_address, today_date, top_k=5
            )
            email_results[email_key] = results
            
            if results and not (len(results) == 1 and 'error' in results[0]):
                print(f"成功解析邮件订单，找到 {len(results)} 个商品项目")
            else:
                error_msg = results[0].get('error', '未知错误') if results else '无结果'
                print(f"邮件处理结果: {error_msg}")
                
        except Exception as e:
            print(f"处理邮件订单失败：{e}")
            email_results[f"email_error_{today_date}"] = [{"error": f"处理失败：{e}"}]
        
        # # print(f"process_email_orders 原始返回值:")
        # # print(f"   类型: {type(email_results)}")
        print(f"   邮件数量: {len(email_results)}")
        print(f"   邮件列表: {list(email_results.keys())}")
        
        return email_results
    
    def process_all_sources(self) -> Dict[str, List[Dict]]:
        """处理所有来源的数据"""
        
        # 1. 检测处理目标
        targets = self.detect_processing_targets()
        
        # 2. 处理PDF文件
        pdf_results = self.process_pdf_files(targets['files']['pdf_files'])
        self.all_results.update(pdf_results)
        
        # 3. 处理图片文件
        image_results = self.process_image_files(targets['files']['image_files'])
        self.all_results.update(image_results)
        
        # 4. 处理邮件订单
        if targets['email_enabled']:
            email_results = self.process_email_orders()
            self.all_results.update(email_results)
        
        # 5. 处理总结
        total_pdf = len(targets['files']['pdf_files'])
        total_images = len(targets['files']['image_files'])
        total_emails = 1 if targets['email_enabled'] else 0
        
        print(f"\n处理总结: PDF文件 {total_pdf} 个，图片文件 {total_images} 个，邮件订单 {total_emails} 个")
        
        # # print(f"process_all_sources 原始返回值:")
        # # print(f"   类型: {type(self.all_results)}")
        print(f"   来源数量: {len(self.all_results)}")
        print(f"   来源列表: {list(self.all_results.keys())}")
        
        return self.all_results
    
    def save_all_results(self, export_json: bool = None) -> bool:
        """保存所有处理结果"""
        
        if not self.all_results:
            print("没有结果需要保存")
            return False
        
        # 如果未指定export_json，使用配置默认值
        if export_json is None:
            export_json = json_config.enabled
        
        print(f"\n最终 all_results 汇总:")
        for file_name, results in self.all_results.items():
            if isinstance(results, str):
                print(f"   {file_name}: {results}")
            else:
                print(f"   {file_name}: {len(results)} 个结果")
        
        # 保存到MySQL数据库
        # print(f"\n开始保存到MySQL数据库...")
        # mysql_success = mysql_handler.save_recognition_results(self.all_results)
        
        # 导出JSON文件
        json_success = True
        if export_json:
            print(f"\n开始导出JSON文件...")
            json_success = json_exporter.export_recognition_results(self.all_results)
        else:
            print(f"\nJSON导出已禁用 (配置: json_config.enabled = {json_config.enabled})")
        
        # overall_success = mysql_success and json_success
        overall_success = json_success
        
        # # print(f"save_all_results 原始返回值:")
        # # print(f"   类型: {type(overall_success)}")
        # # print(f"   MySQL成功: {mysql_success}")
        # # print(f"   JSON成功: {json_success}")
        # # print(f"   总体成功: {overall_success}")
        
        return overall_success
    
    def run_complete_processing(self, force_rebuild_bge: bool = False, export_json: bool = None) -> bool:
        """运行完整的处理流程"""
        
        try:
            # 1. 初始化系统
            self.initialize_system(force_rebuild_bge)
            
            # 2. 处理所有来源
            results = self.process_all_sources()
            
            # 3. 保存结果
            save_success = self.save_all_results(export_json=export_json)
            
            # 4. 显示系统信息
            print("\n💡 BGE向量库已构建，下次运行将直接加载")
            print(f"未匹配阈值: {self.embedding_db.unknown_threshold:.1f}")
            
            # # print(f"run_complete_processing 原始返回值:")
            # # print(f"   类型: {type(save_success)}")
            # # print(f"   值: {save_success}")
            print(f"   处理的来源数: {len(results)}")
            
            return save_success
            
        except Exception as e:
            print(f"系统处理失败: {e}")
            
            # # print(f"run_complete_processing 原始返回值:")
            # # print(f"   类型: {type(False)}")
            # # print(f"   值: False")
            # print(f"   错误信息: {e}")
            
            return False
    
    def export_json_only(self, output_filename: str = None) -> bool:
        """仅导出JSON文件（不保存到MySQL）"""
        
        if not self.all_results:
            print("没有结果需要导出，请先运行处理流程")
            return False
        
        print(f"\n开始导出JSON文件...")
        success = json_exporter.export_recognition_results(self.all_results, output_filename)
        
        if success:
            print("JSON导出完成！")
        else:
            print("JSON导出失败")
        
        return success
    
    def export_single_order_json(self, customer_name: str, order_date: str, 
                                output_filename: str = None) -> bool:
        """导出单个订单的简化JSON格式"""
        
        if not self.all_results:
            print("没有结果需要导出，请先运行处理流程")
            return False
        
        # 将all_results转换为单一列表格式
        all_items = []
        for file_name, results in self.all_results.items():
            if not isinstance(results, str) and not (len(results) == 1 and 'error' in results[0]):
                for item in results:
                    # 添加文件名到每个项目
                    item_copy = item.copy()
                    item_copy['file_name'] = file_name
                    all_items.append(item_copy)
        
        return json_exporter.export_single_order_json(all_items, customer_name, order_date, output_filename)


if __name__ == "__main__":
    """主程序入口"""
    
    # 创建系统实例
    system = OrderRecognitionSystem()
    
    # 运行完整处理
    success = system.run_complete_processing()
    
    if success:
        print("\n系统处理完成！")
        
        # 显示统计信息
        stats = mysql_handler.query_statistics()
        if stats:
            print("\n处理结果统计:")
            for source_type, info in stats.items():
                if source_type != 'total':
                    print(f"   {source_type}: {info['count']}条记录, 平均匹配分数: {info['avg_match_score']:.3f}")
            print(f"   总计: {stats.get('total', 0)}条记录")
    else:
        print("\n系统处理失败")
    
    print(f"main 函数执行完成")




