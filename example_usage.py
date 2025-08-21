#!/usr/bin/env python3
"""
JSON导出功能使用示例
展示如何使用新的JSON导出功能
"""

from main_processor import OrderRecognitionSystem
from config import json_config


def example_basic_usage():
    """基础使用示例"""
    print("🔥 基础JSON导出示例")
    print("="*60)
    
    # 创建系统实例
    system = OrderRecognitionSystem()
    
    # 运行完整处理（默认会根据配置导出JSON）
    success = system.run_complete_processing()
    
    if success:
        print("处理完成！JSON文件已导出到 output/ 目录")
    else:
        print("处理失败")


def example_disable_json():
    """禁用JSON导出示例"""
    print("\n🔥 禁用JSON导出示例")
    print("="*60)
    
    # 创建系统实例
    system = OrderRecognitionSystem()
    
    # 运行处理但不导出JSON
    success = system.run_complete_processing(export_json=False)
    
    if success:
        print("处理完成！只保存到MySQL，未导出JSON")
    else:
        print("处理失败")


def example_custom_json_export():
    """自定义JSON导出示例"""
    print("\n🔥 自定义JSON导出示例")
    print("="*60)
    
    # 创建系统实例
    system = OrderRecognitionSystem()
    
    # 先运行处理（不导出JSON）
    success = system.run_complete_processing(export_json=False)
    
    if success:
        print("处理完成！")
        
        # 手动导出完整JSON
        print("\n导出完整JSON...")
        system.export_json_only("custom_results.json")
        
        # 导出单个订单的简化JSON
        print("\n导出简化订单JSON...")
        system.export_single_order_json(
            customer_name="Tony Wang",
            order_date="2025-01-17",
            output_filename="tony_order_simplified.json"
        )


def example_configuration():
    """配置示例"""
    print("\n🔥 JSON配置示例")
    print("="*60)
    
    print(f"当前JSON配置:")
    print(f"  启用状态: {json_config.enabled}")
    print(f"  输出目录: {json_config.output_directory}")
    print(f"  文件名前缀: {json_config.filename_prefix}")
    print(f"  使用时间戳: {json_config.use_timestamp}")
    print(f"  格式化输出: {json_config.pretty_print}")
    print(f"  包含失败项: {json_config.include_failed_items}")
    print(f"  包含未匹配项: {json_config.include_unknown_items}")
    
    # 临时修改配置
    print("\n临时修改配置...")
    original_prefix = json_config.filename_prefix
    json_config.filename_prefix = "my_custom_results"
    
    print(f"修改文件名前缀为: {json_config.filename_prefix}")
    
    # 恢复原配置
    json_config.filename_prefix = original_prefix
    print(f"恢复文件名前缀为: {json_config.filename_prefix}")


def show_expected_json_format():
    """展示期望的JSON格式"""
    print("\n🔥 期望的JSON格式示例")
    print("="*60)
    
    example_json = """
JSON输出格式（严格按照用户指定格式）:
{
  "customer_name": "Tony Wang",
  "order_date": "2025-03-25",
  "items": [
    {
      "product_id": "P001",
      "matched_name": "Apple MacBook Air M2",
      "original_input": "mac air laptop",
      "quantity": 2,
      "match_score": 0.92,
      "file_name": "image.png"
    },
    {
      "product_id": "P003",
      "matched_name": "Dell 24'' Monitor",
      "original_input": "24 dell screen",
      "quantity": 1,
      "match_score": 0.87,
      "file_name": "image.png"
    }
  ],
  "status": "completed"
}

注意：
- quantity 是数字类型，不是字符串
- match_score 保留2位小数
- 只包含成功匹配的项目（未知项目不包含）
- 格式简洁，不包含额外字段
"""
    
    print(example_json)


if __name__ == "__main__":
    print("JSON导出功能使用示例")
    print("=" * 80)
    
    # 显示期望的JSON格式
    show_expected_json_format()
    
    # 显示配置信息
    example_configuration()
    
    # 注意：以下示例需要实际的数据文件才能运行
    print("\n注意：以下示例需要在 documents/ 目录下有实际的PDF或图片文件才能运行")
    print("如果要运行示例，请取消下面的注释:")
    
    # example_basic_usage()
    # example_disable_json()  
    # example_custom_json_export()
    
    print("\nJSON导出功能集成完成！")
    print("主要功能:")
    print("  自动JSON导出（默认启用）")
    print("  配置驱动的文件命名和格式")
    print("  完整订单JSON + 处理总结JSON")
    print("  简化订单JSON格式")
    print("  灵活的导出控制选项")
