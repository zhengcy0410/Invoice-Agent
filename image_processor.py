#!/usr/bin/env python3
"""
图片识别处理模块
负责图片内容识别和文本解析
"""

import base64
import time
import re
from typing import List, Dict
import dashscope
from dashscope import MultiModalConversation
from config import model_config, file_config


def encode_image_to_base64(image_path: str) -> str:
    """将本地图片转换为 Base64 编码"""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')


def analyze_image_with_multimodel(image_path: str, model_name: str = None, max_retries: int = None) -> str:
    """使用多模型分析图片"""
    
    if model_name is None:
        model_name = model_config.default_model
    
    if max_retries is None:
        max_retries = file_config.max_retries
    
    if model_name not in model_config.available_models:
        print(f"不支持的模型: {model_name}")
        return f"错误：不支持的模型 {model_name}"
    
    provider = model_config.available_models[model_name]["provider"]
    
    prompt = """
请识别图片中的繁体中文文字，提取食材名称、数量和单位信息。

识别规则：
1. 准确识别手写或印刷的食材名称
2. 保持原始数量格式，如"12*12*42"
3. 识别单位：斤、包、盒、顆、支、塊、片、KG等

输出格式：每行一个产品，格式为"品名 数量单位"
直接输出识别结果，不要解释。
"""
    
    # 重试机制
    for attempt in range(max_retries):
        try:
            print(f"正在使用 {model_name} 分析图片 {image_path}... (第 {attempt + 1} 次尝试)")
            
            if provider == "openai":
                result = _analyze_with_openai(image_path, prompt, model_name)
            elif provider == "dashscope":
                result = _analyze_with_dashscope(image_path, prompt, model_name)
            else:
                return f"错误：不支持的提供商 {provider}"
            
            # 检查是否是拒绝回复
            refuse_keywords = ["对不起", "抱歉", "无法", "不能", "sorry", "can't", "cannot"]
            result_text = str(result).lower() if result else ""
            if any(keyword in result_text for keyword in refuse_keywords):
                raise Exception(f"AI无法识别: {result}")
            
            # # print(f"analyze_image_with_multimodel 原始返回值:")
            # # print(f"   类型: {type(result)}")
            # # print(f"   长度: {len(str(result))}")
            print(f"   内容预览: {str(result)[:200]}...")
            
            return result
            
        except Exception as e:
            print(f"尝试 {attempt + 1} 失败: {str(e)}")
            if attempt < max_retries - 1:
                print(f"等待 {file_config.retry_delay} 秒后重试...")
                time.sleep(file_config.retry_delay)
            else:
                print(f"所有重试都失败了，跳过图片 {image_path}")
                return f"错误：无法分析图片 {image_path} - {str(e)}"


def _analyze_with_openai(image_path: str, prompt: str, model: str) -> str:
    """使用OpenAI模型分析图片"""
    # 图片编码
    if image_path.startswith(('http://', 'https://')):
        image_url = image_path
        image_base64 = None
    else:
        image_url = None
        image_base64 = encode_image_to_base64(image_path)

    # 构造 API 请求
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": image_url if image_url else f"data:image/jpeg;base64,{image_base64}"
                    },
                },
            ],
        }
    ]
    
    response = model_config.openai_client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=2000,
    )
    
    return response.choices[0].message.content


def _analyze_with_dashscope(image_path: str, prompt: str, model: str) -> str:
    """使用阿里云百炼模型分析图片"""
    import os
    
    # 准备图片URL或本地路径
    if image_path.startswith(('http://', 'https://')):
        image_url = image_path
    else:
        # 阿里云支持本地文件路径
        image_url = f"file://{os.path.abspath(image_path)}"
    
    # 构造消息
    messages = [
        {
            "role": "user",
            "content": [
                {"text": prompt},
                {"image": image_url}
            ]
        }
    ]
    
    # 调用阿里云百炼API
    response = MultiModalConversation.call(
        model=model,
        messages=messages
    )
    
    if response.status_code == 200:
        # 阿里云返回的内容可能是字符串或列表格式
        content = response.output.choices[0].message.content
        if isinstance(content, list):
            # 如果是列表，提取文本内容
            text_content = ""
            for item in content:
                if isinstance(item, dict) and 'text' in item:
                    text_content += item['text'] + "\n"
                elif isinstance(item, str):
                    text_content += item + "\n"
            return text_content.strip()
        else:
            return content
    else:
        raise Exception(f"阿里云API调用失败: {response.code} - {response.message}")


def parse_recognized_text(text: str) -> List[Dict]:
    """解析识别到的文本，提取品名和数量单位"""
    lines = text.strip().split('\n')
    results = []
    
    for line in lines:
        line = line.strip()
        if not line or line.startswith('```') or line.startswith('解析结果') or line.startswith('错误：'):
            continue
            
        # 使用正则表达式分离品名和数量单位
        match = re.match(r'^(.+?)\s+(.+)$', line)
        if match:
            name_part = match.group(1).strip()
            quantity_unit_part = match.group(2).strip()
            
            # 进一步分离数量和单位
            quantity_unit_match = re.match(r'^(.+?)([a-zA-Z\u4e00-\u9fff]+)$', quantity_unit_part)
            if quantity_unit_match:
                quantity = quantity_unit_match.group(1).strip()
                unit = quantity_unit_match.group(2).strip()
                results.append({
                    'recognized_name': name_part,
                    'quantity': quantity,
                    'unit': unit,
                    'full_text': line
                })
            else:
                results.append({
                    'recognized_name': name_part,
                    'quantity': '',
                    'unit': quantity_unit_part,
                    'full_text': line
                })
        else:
            results.append({
                'recognized_name': line,
                'quantity': '',
                'unit': '',
                'full_text': line
            })
    
    # # print(f"parse_recognized_text 原始返回值:")
    # # print(f"   类型: {type(results)}")
    # # print(f"   长度: {len(results)}")
    if results:
        # # print(f"   第一个元素: {results[0]}")
        print(f"   最后一个元素: {results[-1]}")
    
    return results


def process_single_image(image_path: str, model_name: str = None) -> List[Dict]:
    """处理单张图片，返回解析后的商品列表"""
    
    # 1. 图片识别
    recognized_text = analyze_image_with_multimodel(image_path, model_name)
    
    if recognized_text.startswith("错误："):
        return [{"error": recognized_text}]
    
    # 2. 解析识别结果
    parsed_items = parse_recognized_text(recognized_text)
    
    # # print(f"process_single_image 原始返回值:")
    # # print(f"   类型: {type(parsed_items)}")
    # # print(f"   长度: {len(parsed_items)}")
    if parsed_items:
        pass  # 有解析结果时不需要特殊处理
    
    return parsed_items


def process_multiple_images(image_paths: List[str], model_name: str = None) -> Dict[str, List[Dict]]:
    """批量处理多张图片"""
    
    if model_name is None:
        model_name = model_config.default_model
    
    results = {}
    
    print(f"📷 开始批量处理 {len(image_paths)} 张图片...")
    
    for image_path in image_paths:
        print(f"\n📸 处理图片：{image_path}")
        
        try:
            parsed_items = process_single_image(image_path, model_name)
            results[image_path] = parsed_items
            
            if parsed_items and not (len(parsed_items) == 1 and 'error' in parsed_items[0]):
                print(f"成功识别 {len(parsed_items)} 个商品项目")
            else:
                error_msg = parsed_items[0].get('error', '未知错误') if parsed_items else '无结果'
                print(f"识别失败: {error_msg}")
                
        except Exception as e:
            print(f"处理图片 {image_path} 失败：{e}")
            results[image_path] = [{"error": f"处理失败：{e}"}]
    
    # # print(f"process_multiple_images 原始返回值:")
    # # print(f"   类型: {type(results)}")
    print(f"   文件数量: {len(results)}")
    print(f"   文件列表: {list(results.keys())}")
    
    return results


if __name__ == "__main__":
    # 测试代码
    print("📸 图片识别处理器测试")
    print("注意：这只是测试模块，请在主程序中调用相关函数")
