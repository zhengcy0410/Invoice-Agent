#!/usr/bin/env python3
"""
MySQL数据库操作模块
负责数据库连接、数据保存和查询功能
"""

import mysql.connector
from mysql.connector import Error
from datetime import datetime
from typing import List, Dict, Optional
from config import database_config


class MySQLHandler:
    """MySQL数据库操作处理器"""
    
    def __init__(self):
        self.config = database_config.mysql_config
        self.table_name = database_config.table_name
        
    def get_connection(self):
        """获取数据库连接"""
        try:
            connection = mysql.connector.connect(**self.config)
            return connection
        except Error as e:
            print(f"MySQL连接失败: {e}")
            return None
    
    def save_recognition_results(self, all_results: Dict) -> bool:
        """保存识别结果到MySQL数据库"""
        
        connection = None
        cursor = None
        total_saved = 0
        
        try:
            print("🔌 正在连接到MySQL数据库...")
            connection = self.get_connection()
            if not connection:
                return False
                
            cursor = connection.cursor()
            
            # 准备插入SQL
            insert_sql = f"""
            INSERT INTO {self.table_name} (
                file_name, source_type, standard_name, recognized_name, 
                quantity, unit, product_code, match_score, order_date, 
                customer_code, customer_name
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            """
            
            for file_name, results in all_results.items():
                # 判断文件类型
                if file_name.lower().endswith('.pdf'):
                    source_type = 'pdf'
                elif file_name.lower().startswith('email_'):
                    source_type = 'email'
                else:
                    source_type = 'image'
                
                if isinstance(results, str) or (len(results) == 1 and 'error' in results[0]):
                    print(f"跳过错误结果：{file_name}")
                    continue
                
                # 提取订单信息（PDF和邮件都有这些信息）
                order_date = None
                customer_code = ''
                customer_name = ''
                
                if (source_type == 'pdf' or source_type == 'email') and results:
                    first_item = results[0]
                    if first_item.get('order_date'):
                        try:
                            # 将字符串日期转换为MySQL DATE格式
                            order_date_str = first_item['order_date']
                            order_date = datetime.strptime(order_date_str, '%Y-%m-%d').date()
                        except:
                            order_date = None
                    customer_code = first_item.get('customer_code', '')
                    customer_name = first_item.get('customer_name', '')
                
                # 批量插入数据
                batch_data = []
                for item in results:
                    # 只保存成功识别的项目（跳过"未知"项）
                    if item.get('standard_name') != '未知':
                        batch_data.append((
                            file_name,                              # file_name
                            source_type,                            # source_type
                            item.get('standard_name', ''),         # standard_name
                            item.get('recognized_name', ''),       # recognized_name
                            item.get('quantity', ''),              # quantity
                            item.get('unit', ''),                  # unit
                            item.get('code', ''),                  # product_code
                            item.get('match_score', 0.0),          # match_score
                            order_date,                             # order_date
                            customer_code,                          # customer_code
                            customer_name                           # customer_name
                        ))
                
                if batch_data:
                    cursor.executemany(insert_sql, batch_data)
                    total_saved += len(batch_data)
                    print(f"{file_name}: 保存了 {len(batch_data)} 条记录")
            
            # 提交事务
            connection.commit()
            print(f"\n成功保存到MySQL数据库！")
            print(f"总共保存了 {total_saved} 条识别记录")
            
            # # print(f"save_recognition_results 原始返回值:")
            # # print(f"   类型: {type(True)}")
            # # print(f"   值: True")
            # # print(f"   保存记录数: {total_saved}")
            
            return True
            
        except Error as e:
            print(f"MySQL错误: {e}")
            if connection:
                connection.rollback()
            
            # # print(f"save_recognition_results 原始返回值:")
            # # print(f"   类型: {type(False)}")
            # # print(f"   值: False")
            # print(f"   错误信息: {e}")
            
            return False
            
        finally:
            if connection and connection.is_connected():
                if cursor:
                    cursor.close()
                connection.close()
                print("🔌 MySQL连接已关闭")
    
    def query_statistics(self) -> Dict:
        """查询数据库统计信息"""
        
        connection = None
        cursor = None
        
        try:
            connection = self.get_connection()
            if not connection:
                return {}
                
            cursor = connection.cursor()
            
            # 查询各类型统计
            stats_sql = f"""
            SELECT source_type, COUNT(*) as record_count, 
                   ROUND(AVG(match_score), 3) as avg_match_score
            FROM {self.table_name} 
            GROUP BY source_type
            """
            
            cursor.execute(stats_sql)
            stats_results = cursor.fetchall()
            
            statistics = {}
            for row in stats_results:
                source_type, count, avg_score = row
                statistics[source_type] = {
                    'count': count,
                    'avg_match_score': float(avg_score) if avg_score else 0.0
                }
            
            # 查询总记录数
            cursor.execute(f"SELECT COUNT(*) FROM {self.table_name}")
            total_count = cursor.fetchone()[0]
            statistics['total'] = total_count
            
            # # print(f"query_statistics 原始返回值:")
            # # print(f"   类型: {type(statistics)}")
            # # print(f"   内容: {statistics}")
            
            return statistics
            
        except Error as e:
            print(f"查询统计信息失败: {e}")
            return {}
            
        finally:
            if connection and connection.is_connected():
                if cursor:
                    cursor.close()
                connection.close()
    
    def query_records_by_type(self, source_type: str, limit: int = 10) -> List[Dict]:
        """根据类型查询记录"""
        
        connection = None
        cursor = None
        
        try:
            connection = self.get_connection()
            if not connection:
                return []
                
            cursor = connection.cursor()
            
            query_sql = f"""
            SELECT file_name, standard_name, recognized_name, quantity, unit, 
                   match_score, order_date, customer_code, customer_name
            FROM {self.table_name} 
            WHERE source_type = %s 
            ORDER BY created_at DESC 
            LIMIT %s
            """
            
            cursor.execute(query_sql, (source_type, limit))
            records = cursor.fetchall()
            
            # 转换为字典格式
            result_list = []
            for record in records:
                result_list.append({
                    'file_name': record[0],
                    'standard_name': record[1],
                    'recognized_name': record[2],
                    'quantity': record[3],
                    'unit': record[4],
                    'match_score': float(record[5]) if record[5] else 0.0,
                    'order_date': record[6],
                    'customer_code': record[7],
                    'customer_name': record[8]
                })
            
            # # print(f"query_records_by_type 原始返回值:")
            # # print(f"   类型: {type(result_list)}")
            # # print(f"   长度: {len(result_list)}")
            if result_list:
                pass  # 有结果时不需要特殊处理
            
            return result_list
            
        except Error as e:
            print(f"查询记录失败: {e}")
            return []
            
        finally:
            if connection and connection.is_connected():
                if cursor:
                    cursor.close()
                connection.close()
    
    def clear_table(self) -> bool:
        """清空数据表"""
        
        connection = None
        cursor = None
        
        try:
            connection = self.get_connection()
            if not connection:
                return False
                
            cursor = connection.cursor()
            cursor.execute(f"TRUNCATE TABLE {self.table_name}")
            connection.commit()
            
            print(f"数据表 {self.table_name} 已清空")
            return True
            
        except Error as e:
            print(f"清空数据表失败: {e}")
            return False
            
        finally:
            if connection and connection.is_connected():
                if cursor:
                    cursor.close()
                connection.close()


# 全局MySQL处理器实例
mysql_handler = MySQLHandler()


if __name__ == "__main__":
    # 测试代码
    print("MySQL数据库处理器测试")
    print("注意：这只是测试模块，请在主程序中调用相关函数")
