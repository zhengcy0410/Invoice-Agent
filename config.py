#!/usr/bin/env python3
"""
系统配置管理模块
包含所有的配置信息：模型配置、数据库配置、邮箱配置等
"""

from openai import OpenAI
import dashscope


class ModelConfig:
    """AI模型配置管理"""
    
    def __init__(self):
        # OpenAI配置
        self.openai_client = OpenAI(
            api_key="你的apikey",
            timeout=60.0
        )
        
        # 阿里云百炼配置
        dashscope.api_key = "你的apikey"
        
        # 可用模型列表
        self.available_models = {
            "gpt-4o": {
                "provider": "openai",
                "description": "OpenAI GPT-4o 多模态模型"
            },
            "qwen-vl-plus": {
                "provider": "dashscope", 
                "description": "阿里云千问VL-Plus模型"
            },
            "qwen-vl-max": {
                "provider": "dashscope",
                "description": "阿里云千问VL-Max模型（最强性能）"
            }
        }
        
        # 默认模型
        self.default_model = "qwen-vl-max"


class DatabaseConfig:
    """数据库配置管理"""
    
    def __init__(self):
        # MySQL连接配置
        self.mysql_config = {
            'host': 'localhost',
            'user': 'root',
            'password': '19900410',
            'database': 'invoice_agent',
            'charset': 'utf8mb4',
            'collation': 'utf8mb4_unicode_ci'
        }
        
        # 表名配置
        self.table_name = 'order_recognition'


class EmailConfig:
    """邮箱配置管理"""
    
    def __init__(self):
        # 支持的邮箱配置
        self.email_configs = [
            {
                "email": "389678070@qq.com",  # QQ邮箱
                "password": "gkhjmjxglyjkbjaa",  # QQ邮箱授权码
                "type": "QQ邮箱",
                "imap_server": "imap.qq.com",
                "imap_port": 993,
                "smtp_server": "smtp.qq.com",
                "smtp_port": 587
            },
            {
                "email": "zhengcy0410@gmail.com",  # Gmail备用
                "password": "aA.6354030009",  # Gmail应用密码
                "type": "Gmail",
                "imap_server": "imap.gmail.com",
                "imap_port": 993,
                "smtp_server": "smtp.gmail.com",
                "smtp_port": 587
            }
        ]
        
        # 默认使用第一个配置（QQ邮箱）
        self.default_config = self.email_configs[0]


class BGEConfig:
    """BGE-M3模型配置管理"""
    
    def __init__(self):
        # BGE模型路径配置
        self.local_model_path = "/Users/zhengchunyuan/Documents/pythonProject/models/bge-m3-local"
        self.remote_model_path = "BAAI/bge-m3"
        
        # 向量库配置
        self.embedding_file = "product_embeddings_bge.pkl"
        self.faiss_index_file = "product_embeddings_bge.faiss"
        self.excel_file = "客戶訂單資料.xlsx"
        
        # 匹配参数配置
        self.embedding_dim = 1024
        self.unknown_threshold = 0.6
        self.default_top_k = 5
        
        # Chunk类型权重配置
        self.chunk_type_weights = {
            'alias': 1.2,    # 别名匹配权重最高
            'main': 1.1,     # 完整名称匹配
            'core': 0.9      # 核心词匹配权重略低
        }


class FileConfig:
    """文件处理配置管理"""
    
    def __init__(self):
        # 支持的文件扩展名
        self.image_extensions = ['*.png', '*.jpg', '*.jpeg', '*.bmp', '*.gif', '*.tiff']
        self.pdf_extensions = ['*.pdf']
        
        # 文件搜索目录
        self.search_directories = ['.', 'documents']
        
        # 处理参数
        self.max_retries = 3
        self.retry_delay = 10  # 秒


class JSONConfig:
    """JSON导出配置管理"""
    
    def __init__(self):
        # JSON输出配置
        self.enabled = True  # 是否启用JSON导出
        self.output_directory = "output"  # 输出目录
        
        # JSON格式配置
        self.include_failed_items = False  # 是否包含失败的项目
        self.include_unknown_items = False  # 是否包含未匹配的项目
        self.pretty_print = True  # 是否格式化输出
        self.encoding = 'utf-8'  # 文件编码
        
        # 文件命名配置
        self.use_timestamp = True  # 文件名是否包含时间戳
        self.filename_prefix = "recognition_results"  # 文件名前缀
        self.summary_filename_prefix = "processing_summary"  # 总结文件名前缀


# 全局配置实例
model_config = ModelConfig()
database_config = DatabaseConfig()
email_config = EmailConfig()
bge_config = BGEConfig()
file_config = FileConfig()
json_config = JSONConfig()


def get_config_summary():
    """获取配置信息摘要"""
    return {
        "models": list(model_config.available_models.keys()),
        "default_model": model_config.default_model,
        "database": database_config.mysql_config['database'],
        "email_accounts": [cfg["email"] for cfg in email_config.email_configs],
        "bge_threshold": bge_config.unknown_threshold,
        "supported_formats": {
            "images": file_config.image_extensions,
            "documents": file_config.pdf_extensions
        },
        "json_export": {
            "enabled": json_config.enabled,
            "output_directory": json_config.output_directory,
            "include_failed_items": json_config.include_failed_items
        }
    }


if __name__ == "__main__":
    
    summary = get_config_summary()
    for key, value in summary.items():
        print(f"{key}: {value}")
