#!/usr/bin/env python3
"""
文件检测和管理模块
负责自动检测各类型文件和目录管理
"""

import glob
import os
from typing import Dict, List
from config import file_config


def detect_all_files(search_dirs: List[str] = None) -> Dict:
    """自动检测所有需要处理的文件"""
    
    if search_dirs is None:
        search_dirs = file_config.search_directories
    
    print("文件检测模块启动...")
    
    # 检查搜索目录
    valid_dirs = []
    for search_dir in search_dirs:
        if os.path.exists(search_dir):
            valid_dirs.append(search_dir)
            if search_dir != '.':
                print(f"发现目录: {search_dir}")
    
    if not valid_dirs:
        print("没有找到有效的搜索目录")
        valid_dirs = ['.']  # 默认当前目录
    
    # 查找各类型文件
    image_files = []
    pdf_files = []
    
    for search_dir in valid_dirs:
        # 查找图片文件
        for ext in file_config.image_extensions:
            pattern = os.path.join(search_dir, ext)
            found_images = glob.glob(pattern)
            image_files.extend(found_images)
        
        # 查找PDF文件
        for ext in file_config.pdf_extensions:
            pattern = os.path.join(search_dir, ext)
            found_pdfs = glob.glob(pattern)
            pdf_files.extend(found_pdfs)
    
    print(f"文件检测结果：")
    print(f"   找到图片文件：{len(image_files)} 个 {image_files}")
    print(f"   找到PDF文件：{len(pdf_files)} 个 {pdf_files}")
    
    # 返回检测结果
    detection_result = {
        'pdf_files': pdf_files,
        'image_files': image_files,
        'total_files': len(pdf_files) + len(image_files),
        'search_directories': valid_dirs
    }
    
    # # print(f"detect_all_files 原始返回值:")
    # # print(f"   类型: {type(detection_result)}")
    # # print(f"   内容: {detection_result}")
    
    return detection_result


def check_file_exists(file_path: str) -> bool:
    """检查文件是否存在"""
    exists = os.path.exists(file_path)
    
    # # print(f"check_file_exists 原始返回值:")
    # # print(f"   类型: {type(exists)}")
    # # print(f"   值: {exists}")
    print(f"   文件路径: {file_path}")
    
    return exists


def get_file_info(file_path: str) -> Dict:
    """获取文件信息"""
    
    if not os.path.exists(file_path):
        return {"error": "文件不存在"}
    
    try:
        stat = os.stat(file_path)
        file_info = {
            'path': file_path,
            'name': os.path.basename(file_path),
            'size': stat.st_size,
            'modified_time': stat.st_mtime,
            'is_file': os.path.isfile(file_path),
            'is_dir': os.path.isdir(file_path),
            'extension': os.path.splitext(file_path)[1].lower()
        }
        
        # # print(f"get_file_info 原始返回值:")
        # # print(f"   类型: {type(file_info)}")
        # # print(f"   内容: {file_info}")
        
        return file_info
        
    except Exception as e:
        error_result = {"error": f"获取文件信息失败: {e}"}
        
        # # print(f"get_file_info 原始返回值:")
        # # print(f"   类型: {type(error_result)}")
        # # print(f"   内容: {error_result}")
        
        return error_result


def categorize_files_by_type(file_paths: List[str]) -> Dict:
    """根据文件类型分类文件"""
    
    categorized = {
        'images': [],
        'pdfs': [],
        'others': []
    }
    
    for file_path in file_paths:
        if not os.path.exists(file_path):
            continue
            
        extension = os.path.splitext(file_path)[1].lower()
        
        if any(ext.replace('*', '') == extension for ext in file_config.image_extensions):
            categorized['images'].append(file_path)
        elif any(ext.replace('*', '') == extension for ext in file_config.pdf_extensions):
            categorized['pdfs'].append(file_path)
        else:
            categorized['others'].append(file_path)
    
    # # print(f"categorize_files_by_type 原始返回值:")
    # # print(f"   类型: {type(categorized)}")
    # # print(f"   内容: {categorized}")
    
    return categorized


if __name__ == "__main__":
    # 测试代码
    print("文件检测器测试")
    
    # 测试文件检测
    files = detect_all_files()
    print(f"\n检测到的文件: {files}")
    
    # 测试文件分类
    all_files = files['pdf_files'] + files['image_files']
    if all_files:
        categorized = categorize_files_by_type(all_files)
        print(f"\n文件分类结果: {categorized}")
