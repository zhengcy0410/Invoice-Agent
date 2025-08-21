#!/usr/bin/env python3
"""
BGE-M3检索和匹配功能模块
负责向量数据库构建、相似度检索和智能匹配
"""

import pandas as pd
import numpy as np
import faiss
import pickle
import os
import re
from typing import List, Dict, Optional
from sentence_transformers import SentenceTransformer
from config import bge_config


class ProductChunk:
    """产品chunk数据结构"""
    def __init__(self, text: str, product_name: str, unit: str, code: str, chunk_type: str):
        self.text = text              # chunk文本
        self.product_name = product_name  # 原始产品名
        self.unit = unit             # 单位
        self.code = code             # 产品编号
        self.chunk_type = chunk_type # chunk类型: 'main', 'alias', 'core'


class BGEProductEmbeddingDB:
    """基于BGE-M3的产品名称向量数据库"""
    
    def __init__(self, model_path=None, embedding_dim=None):
        self.embedding_dim = embedding_dim or bge_config.embedding_dim
        self.index = None
        self.chunks = []  # ProductChunk列表
        self.embeddings = None
        
        # 确定模型路径
        if model_path is None:
            # 优先使用本地模型路径
            if os.path.exists(bge_config.local_model_path):
                model_path = bge_config.local_model_path
                print(f"使用本地BGE-M3模型: {model_path}")
            else:
                model_path = bge_config.remote_model_path
                print(f"使用远程BGE-M3模型: {model_path}")
        
        self.model_path = model_path
        
        # 初始化BGE-M3模型
        print(f"正在加载BGE-M3模型: {model_path}")
        try:
            self.bge_model = SentenceTransformer(model_path)
            print(f"BGE-M3模型加载成功，embedding维度: {self.bge_model.get_sentence_embedding_dimension()}")
            self.embedding_dim = self.bge_model.get_sentence_embedding_dimension()
        except Exception as e:
            print(f"BGE-M3模型加载失败: {e}")
            print("💡 请先安装: pip install sentence-transformers")
            raise e
        
        # 未匹配阈值
        self.unknown_threshold = bge_config.unknown_threshold
        
    def get_embedding(self, text: str) -> List[float]:
        """使用BGE-M3获取文本embedding"""
        try:
            embedding = self.bge_model.encode(text, normalize_embeddings=True)
            return embedding.tolist()
        except Exception as e:
            print(f"获取embedding失败: {e}")
            return [0.0] * self.embedding_dim
    
    def create_product_chunks(self, product_name: str, unit: str, code: str) -> List[ProductChunk]:
        """为单个产品创建多层次chunks"""
        chunks = []
        
        # 1. 主chunk: 完整产品名称
        chunks.append(ProductChunk(
            text=product_name,
            product_name=product_name,
            unit=unit,
            code=code,
            chunk_type="main"
        ))
        
        # 2. 别名chunks: 按 / 和 \ 分割
        aliases = re.split(r'[/\\]', product_name)
        for alias in aliases:
            alias = alias.strip()
            if alias and alias != product_name:  # 避免重复
                chunks.append(ProductChunk(
                    text=alias,
                    product_name=product_name,
                    unit=unit,
                    code=code,
                    chunk_type="alias"
                ))
        
        # 3. 核心词chunks: 提取关键词
        core_words = self.extract_core_words(product_name)
        for core_word in core_words:
            if len(core_word) >= 2 and core_word not in [chunk.text for chunk in chunks]:
                chunks.append(ProductChunk(
                    text=core_word,
                    product_name=product_name,
                    unit=unit,
                    code=code,
                    chunk_type="core"
                ))
        
        return chunks
    
    def extract_core_words(self, product_name: str) -> List[str]:
        """提取产品名称中的核心词汇"""
        core_words = []
        
        # 常见食材核心词模式
        food_patterns = [
            r'(肉|排|菜|瓜|豆|蛋|菇|筍|蔥|蒜|薑)',  # 基础食材
            r'(雞|豬|牛|羊|魚|蝦)',                # 肉类
            r'(白|紅|青|黃|綠)',                   # 颜色
        ]
        
        # 移除特殊符号
        clean_name = re.sub(r'[/\\()]', '', product_name)
        
        for pattern in food_patterns:
            matches = re.findall(pattern, clean_name)
            core_words.extend(matches)
        
        # 去重并返回
        return list(set(core_words))
    
    def load_products_from_excel(self, excel_path: str) -> Dict:
        """从Excel文件加载产品数据"""
        try:
            df = pd.read_excel(excel_path)
            products_data = {
                'names': [],
                'units': [],
                'codes': []
            }
            
            for index, row in df.iterrows():
                product_name = str(row['品名']).strip() if pd.notna(row['品名']) else ""
                unit = str(row['單位']).strip() if pd.notna(row['單位']) else ""
                code = str(row['品號']).strip() if pd.notna(row['品號']) else f"P{index:06d}"
                
                if product_name and unit and product_name != 'nan' and unit != 'nan':
                    products_data['names'].append(product_name)
                    products_data['units'].append(unit)
                    products_data['codes'].append(code)
            
            print(f"从Excel文件成功读取 {len(products_data['names'])} 个产品")
            
            # # print(f"load_products_from_excel 原始返回值:")
            # # print(f"   类型: {type(products_data)}")
            print(f"   产品数量: {len(products_data['names'])}")
            print(f"   键: {list(products_data.keys())}")
            
            return products_data
            
        except Exception as e:
            print(f"读取Excel文件失败: {e}")
            return {'names': [], 'units': [], 'codes': []}
    
    def build_embeddings(self, product_names: List[str], product_units: List[str], 
                        product_codes: List[str], save_path: str = None):
        """构建多层次chunk的embedding向量库"""
        
        if save_path is None:
            save_path = bge_config.embedding_file
            
        print("开始构建BGE-M3多层次chunk向量库...")
        
        # 创建所有chunks
        all_chunks = []
        for name, unit, code in zip(product_names, product_units, product_codes):
            chunks = self.create_product_chunks(name, unit, code)
            all_chunks.extend(chunks)
        
        self.chunks = all_chunks
        print(f"总共创建了 {len(all_chunks)} 个chunks（{len(product_names)}个产品）")
        
        # 统计chunk类型分布
        chunk_types = {}
        for chunk in all_chunks:
            chunk_types[chunk.chunk_type] = chunk_types.get(chunk.chunk_type, 0) + 1
        print(f"   - 主chunks: {chunk_types.get('main', 0)}")
        print(f"   - 别名chunks: {chunk_types.get('alias', 0)}")
        print(f"   - 核心词chunks: {chunk_types.get('core', 0)}")
        
        # 批量获取embeddings
        embeddings = []
        
        # 智能计算batch_size：根据文本长度动态调整
        avg_text_length = sum(len(chunk.text) for chunk in all_chunks) / len(all_chunks)
        if avg_text_length <= 20:
            batch_size = 60   # 短文本（如食材名称）
        elif avg_text_length <= 100:
            batch_size = 45   # 中短文本
        elif avg_text_length <= 300:
            batch_size = 25   # 中等文本
        else:
            batch_size = 10   # 长文本
            
        print(f"平均文本长度: {avg_text_length:.1f} 字符，使用batch_size: {batch_size}")
        
        print("正在生成embeddings...")
        for i in range(0, len(all_chunks), batch_size):
            batch_chunks = all_chunks[i:i + batch_size]
            batch_texts = [chunk.text for chunk in batch_chunks]
            
            print(f"   处理第 {i//batch_size + 1} 批次，共 {len(batch_texts)} 个chunks...")
            
            # BGE模型支持批量处理
            batch_embeddings = self.bge_model.encode(batch_texts, normalize_embeddings=True)
            embeddings.extend(batch_embeddings)
        
        self.embeddings = np.array(embeddings).astype('float32')
        
        # 构建FAISS索引
        print("构建FAISS向量索引...")
        self.index = faiss.IndexFlatIP(self.embedding_dim)  # 使用内积相似度
        self.index.add(self.embeddings)
        
        # 保存到文件
        self.save_to_file(save_path)
        print(f"BGE-M3向量库构建完成，已保存到 {save_path}")
        
        # 测试一些样例匹配
        test_queries = ["豬皮", "腩排", "蒜泥"]
        for query in test_queries:
            results = self.search_similar_products(query, top_k=3)
            if results:
                print(f"   '{query}' -> '{results[0]['standard_name']}' (相似度: {results[0]['similarity']:.3f})")
    
    def save_to_file(self, save_path: str):
        """保存向量库到文件"""
        data = {
            'embeddings': self.embeddings,
            'chunks': [
                {
                    'text': chunk.text,
                    'product_name': chunk.product_name,
                    'unit': chunk.unit,
                    'code': chunk.code,
                    'chunk_type': chunk.chunk_type
                } for chunk in self.chunks
            ],
            'embedding_dim': self.embedding_dim,
            'model_path': self.model_path,
            'unknown_threshold': self.unknown_threshold
        }
        
        with open(save_path, 'wb') as f:
            pickle.dump(data, f)
        
        # 单独保存FAISS索引
        faiss.write_index(self.index, save_path.replace('.pkl', '.faiss'))
    
    def load_from_file(self, save_path: str = None) -> bool:
        """从文件加载向量库"""
        
        if save_path is None:
            save_path = bge_config.embedding_file
            
        try:
            if not os.path.exists(save_path):
                return False
            
            with open(save_path, 'rb') as f:
                data = pickle.load(f)
            
            self.embeddings = data['embeddings']
            self.embedding_dim = data['embedding_dim']
            self.model_path = data.get('model_path', bge_config.remote_model_path)
            self.unknown_threshold = data.get('unknown_threshold', bge_config.unknown_threshold)
            
            # 重建chunks
            self.chunks = []
            for chunk_data in data['chunks']:
                chunk = ProductChunk(
                    text=chunk_data['text'],
                    product_name=chunk_data['product_name'],
                    unit=chunk_data['unit'],
                    code=chunk_data['code'],
                    chunk_type=chunk_data['chunk_type']
                )
                self.chunks.append(chunk)
            
            # 加载FAISS索引
            index_path = save_path.replace('.pkl', '.faiss')
            if os.path.exists(index_path):
                self.index = faiss.read_index(index_path)
            else:
                # 重建索引
                self.index = faiss.IndexFlatIP(self.embedding_dim)
                self.index.add(self.embeddings)
            
            # 重新加载BGE模型
            if not hasattr(self, 'bge_model'):
                self.bge_model = SentenceTransformer(self.model_path)
            
            print(f"从文件加载了 {len(self.chunks)} 个chunks的BGE向量库")
            
            # # print(f"load_from_file 原始返回值:")
            # # print(f"   类型: {type(True)}")
            # # print(f"   值: True")
            print(f"   加载的chunks数量: {len(self.chunks)}")
            
            return True
            
        except Exception as e:
            print(f"加载BGE向量库失败: {e}")
            # # print(f"load_from_file 原始返回值:")
            # # print(f"   类型: {type(False)}")
            # # print(f"   值: False")
            return False
    
    def search_similar_products(self, query_text: str, top_k: int = None) -> List[Dict]:
        """搜索最相似的产品，使用智能匹配策略"""
        
        if top_k is None:
            top_k = bge_config.default_top_k
            
        if self.index is None:
            return []
        
        # 获取查询文本的embedding
        query_embedding = np.array([self.get_embedding(query_text)]).astype('float32')
        
        # 搜索最相似的向量
        similarities, indices = self.index.search(query_embedding, top_k * 3)  # 搜索更多候选
        
        # 智能匹配策略
        results = []
        seen_products = set()
        
        for sim, idx in zip(similarities[0], indices[0]):
            if idx < len(self.chunks):
                chunk = self.chunks[idx]
                
                # 避免重复同一产品
                if chunk.product_name in seen_products:
                    continue
                
                # 计算匹配质量分数
                match_quality = self.calculate_match_quality(query_text, chunk, float(sim))
                
                # 应用阈值过滤
                if match_quality >= self.unknown_threshold:
                    result = {
                        'standard_name': chunk.product_name,
                        'unit': chunk.unit,
                        'code': chunk.code,
                        'similarity': float(sim),
                        'match_score': match_quality,
                        'chunk_type': chunk.chunk_type,
                        'matched_text': chunk.text
                    }
                    results.append(result)
                    seen_products.add(chunk.product_name)
                    
                    if len(results) >= top_k:
                        break
        
        # # print(f"search_similar_products 原始返回值:")
        # # print(f"   类型: {type(results)}")
        # # print(f"   长度: {len(results)}")
        print(f"   查询词: '{query_text}'")
        if results:
            print(f"   最佳匹配: {results[0]}")
        
        return results
    
    def calculate_match_quality(self, query: str, chunk: ProductChunk, similarity: float) -> float:
        """计算匹配质量分数"""
        # 基础相似度
        base_score = similarity
        
        # chunk类型权重
        weight = bge_config.chunk_type_weights.get(chunk.chunk_type, 1.0)
        
        # 长度匹配度：查询词和chunk文本长度相似性
        len_similarity = 1.0 - abs(len(query) - len(chunk.text)) / max(len(query), len(chunk.text))
        
        # 综合分数
        final_score = base_score * weight * (0.8 + 0.2 * len_similarity)
        
        return min(final_score, 1.0)  # 限制在1.0以内


def process_items_with_bge_matching(items: List[Dict], embedding_db: BGEProductEmbeddingDB, 
                                   source_type: str = 'unknown', model_used: str = 'unknown',
                                   order_info: Dict = None, top_k: int = None) -> List[Dict]:
    """使用BGE匹配处理商品项目列表"""
    
    if top_k is None:
        top_k = bge_config.default_top_k
        
    if order_info is None:
        order_info = {}
    
    matched_results = []
    
    print(f"开始BGE匹配处理 {len(items)} 个商品项目...")
    
    for item in items:
        # 提取商品信息
        if 'product_name' in item:
            product_name = item['product_name']
        elif 'recognized_name' in item:
            product_name = item['recognized_name']
        else:
            continue
            
        quantity = item.get('quantity', '')
        unit = item.get('unit', '')
        
        if not product_name:
            continue
        
        # 使用BGE向量搜索找到最相似的标准名称
        similar_products = embedding_db.search_similar_products(product_name, top_k=top_k)
        
        if similar_products and similar_products[0]['match_score'] >= embedding_db.unknown_threshold:
            # 找到匹配项
            best_match = similar_products[0]
            
            matched_results.append({
                'standard_name': best_match['standard_name'],
                'recognized_name': product_name,
                'quantity': quantity,
                'unit': unit if unit else best_match['unit'],
                'match_score': best_match['match_score'],
                'similarity': best_match['similarity'],
                'code': best_match['code'],
                'chunk_type': best_match['chunk_type'],
                'matched_text': best_match['matched_text'],
                'candidates': similar_products,
                'model_used': model_used,
                'source_type': source_type,
                'order_date': order_info.get('order_date'),
                'customer_code': order_info.get('customer_code'),
                'customer_name': order_info.get('customer_name'),
                'full_row': item.get('full_row', [])
            })
        else:
            # 没有找到匹配项或相似度太低，标记为未知
            matched_results.append({
                'standard_name': '未知',
                'recognized_name': product_name,
                'quantity': quantity,
                'unit': unit,
                'match_score': 0.0,
                'similarity': similar_products[0]['similarity'] if similar_products else 0.0,
                'code': '',
                'chunk_type': 'unknown',
                'matched_text': '',
                'candidates': similar_products[:3] if similar_products else [],
                'model_used': model_used,
                'source_type': source_type,
                'order_date': order_info.get('order_date'),
                'customer_code': order_info.get('customer_code'),
                'customer_name': order_info.get('customer_name'),
                'full_row': item.get('full_row', [])
            })
    
    # # print(f"process_items_with_bge_matching 原始返回值:")
    # # print(f"   类型: {type(matched_results)}")
    # # print(f"   长度: {len(matched_results)}")
    if matched_results:
        # # print(f"   第一个元素: {matched_results[0]}")
        print(f"   最后一个元素: {matched_results[-1]}")
    
    return matched_results


def initialize_bge_database(force_rebuild: bool = False) -> BGEProductEmbeddingDB:
    """初始化BGE向量数据库"""
    
    embedding_db = BGEProductEmbeddingDB()
    
    # 检查是否已有预构建的向量库
    if not force_rebuild and embedding_db.load_from_file():
        print("成功加载预构建的BGE向量库")
        return embedding_db
    
    print("📥 未找到BGE预构建向量库或强制重建，开始构建...")
    
    # 从Excel加载产品数据
    products_data = embedding_db.load_products_from_excel(bge_config.excel_file)
    
    if not products_data['names']:
        print("无法加载产品数据")
        raise Exception("无法加载产品数据")
    
    # 构建BGE embedding向量库
    embedding_db.build_embeddings(
        products_data['names'],
        products_data['units'],
        products_data['codes']
    )
    
    # # print(f"initialize_bge_database 原始返回值:")
    # # print(f"   类型: {type(embedding_db)}")
    print(f"   对象: {embedding_db}")
    print(f"   chunks数量: {len(embedding_db.chunks)}")
    
    return embedding_db


if __name__ == "__main__":
    # 测试代码
    print("🧠 BGE-M3检索和匹配器测试")
    print("注意：这只是测试模块，请在主程序中调用相关函数")
