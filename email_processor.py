#!/usr/bin/env python3
"""
邮件订单处理器（模块化版本）
从邮箱读取订单邮件，复用BGE-RAG匹配功能
"""

import imaplib
import email
import re
import html
from datetime import datetime
from typing import List, Dict, Optional
from config import email_config
from utils import clean_text, validate_date_format, extract_customer_info, print_debug_info
from bge_matcher import process_items_with_bge_matching


def connect_to_email(email_address: str, password: str) -> Optional[imaplib.IMAP4_SSL]:
    """连接到邮箱（支持Gmail和QQ邮箱）"""
    try:
        # 根据邮箱地址判断邮箱类型
        if "@gmail.com" in email_address:
            server = "imap.gmail.com"
            port = 993
            email_type = "Gmail"
        elif "@qq.com" in email_address:
            server = "imap.qq.com"
            port = 993
            email_type = "QQ邮箱"
        else:
            print(f"不支持的邮箱类型: {email_address}")
            return None
        
        print(f"🔌 正在连接到{email_type}: {email_address}")
        print(f"   服务器: {server}:{port}")
        
        # 创建SSL连接
        mail = imaplib.IMAP4_SSL(server, port)
        
        # 登录
        mail.login(email_address, password)
        print(f"{email_type}登录成功")
        
        print_debug_info("connect_to_email", mail, f"邮箱连接: {email_type}")
        return mail
        
    except Exception as e:
        print(f"邮箱连接失败: {e}")
        return None


def search_order_emails(mail: imaplib.IMAP4_SSL, sender_email: str, date_str: str = None) -> List[bytes]:
    """搜索指定的订单邮件"""
    try:
        # 选择收件箱
        mail.select("inbox")
        
        # 如果没有指定日期，使用今天的日期
        if date_str is None:
            date_str = datetime.now().strftime("%Y%m%d")
        
        # 构建搜索标题
        # subject_pattern = f"{date_str}銷售訂單"
        subject_pattern = "20250818銷售訂單"
        
        # print(f"搜索邮件:")
        # print(f"   发送方: {sender_email}")
        # print(f"   标题包含: {subject_pattern}")
        
        # 搜索邮件 - 处理中文编码
        try:
            # 尝试UTF-8编码搜索
            search_criteria = f'(FROM "{sender_email}" SUBJECT "{subject_pattern}")'
            status, messages = mail.search(None, search_criteria)
        except:
            # 如果UTF-8失败，尝试只搜索发送方
            print("中文标题搜索失败，改为搜索发送方邮件")
            search_criteria = f'FROM "{sender_email}"'
            status, messages = mail.search(None, search_criteria)
        
        if status != 'OK':
            print("邮件搜索失败")
            return []
        
        email_ids = messages[0].split()
        print(f"找到 {len(email_ids)} 封匹配的邮件")
        
        print_debug_info("search_order_emails", email_ids, f"搜索条件: {search_criteria}")
        return email_ids
        
    except Exception as e:
        print(f"搜索邮件失败: {e}")
        print_debug_info("search_order_emails", [], f"搜索失败: {e}")
        return []


def extract_email_content(mail: imaplib.IMAP4_SSL, email_id: bytes) -> Dict:
    """提取邮件内容"""
    try:
        # 获取完整邮件内容
        status, msg_data = mail.fetch(email_id, "(RFC822)")
        
        if status != 'OK':
            error_result = {"error": "无法获取邮件内容"}
            print_debug_info("extract_email_content", error_result, "获取邮件失败")
            return error_result
        
        # 解析邮件
        email_message = email.message_from_bytes(msg_data[0][1])
        
        # 获取基本信息
        subject = email_message.get("Subject", "")
        sender = email_message.get("From", "")
        date = email_message.get("Date", "")
        
        # print(f"邮件信息:")
        # print(f"   主题: {subject}")
        # print(f"   发送方: {sender}")
        # print(f"   日期: {date}")
        
        # 提取邮件正文
        email_content = extract_email_body(email_message)
        
        result = {
            "subject": subject,
            "sender": sender,
            "date": date,
            "content": email_content
        }
        
        print_debug_info("extract_email_content", result, f"邮件ID: {email_id}")
        return result
        
    except Exception as e:
        print(f"提取邮件内容失败: {e}")
        error_result = {"error": f"提取邮件内容失败: {e}"}
        print_debug_info("extract_email_content", error_result, f"提取失败: {e}")
        return error_result


def extract_email_body(email_message) -> str:
    """提取邮件正文内容"""
    email_content = ""
    
    if email_message.is_multipart():
        # 多部分邮件
        for part in email_message.walk():
            content_type = part.get_content_type()
            if content_type == "text/plain":
                try:
                    payload = part.get_payload(decode=True)
                    if payload:
                        # 尝试不同编码方式
                        for encoding in ['utf-8', 'gb18030', 'gbk']:
                            try:
                                email_content = payload.decode(encoding)
                                print(f"纯文本部分使用{encoding}解码成功")
                                break
                            except:
                                continue
                        else:
                            # 如果直接解码失败，获取原始payload（可能是Base64）
                            email_content = part.get_payload()
                            print("获取原始payload（可能需要Base64解码）")
                        break
                except:
                    try:
                        email_content = part.get_payload()
                        print("获取原始文本payload")
                    except:
                        continue
            elif content_type == "text/html" and not email_content:
                # 如果没有纯文本，尝试HTML
                try:
                    payload = part.get_payload(decode=True)
                    if payload:
                        html_content = payload.decode('utf-8')
                        # 简单的HTML到文本转换
                        email_content = html.unescape(re.sub('<[^<]+?>', '', html_content))
                except:
                    continue
    else:
        # 单部分邮件
        try:
            payload = email_message.get_payload(decode=True)
            if payload:
                email_content = payload.decode('utf-8')
            else:
                email_content = email_message.get_payload()
        except:
            email_content = str(email_message.get_payload())
    
    # 处理Base64编码内容
    email_content = decode_base64_content(email_content)
    
    return email_content.strip()


def decode_base64_content(content: str) -> str:
    """解码Base64编码的邮件内容"""
    if not content or len(content) < 50:
        return content
    
    # 检查是否是Base64编码的内容
    import string
    base64_chars = string.ascii_letters + string.digits + '+/='
    is_base64_like = all(c in base64_chars or c.isspace() for c in content)
    
    if is_base64_like:
        try:
            import base64
            clean_content = content.replace('\n', '').replace('\r', '').replace(' ', '')
            
            # 尝试不同编码方式解码
            for encoding in ['gb18030', 'utf-8', 'gbk']:
                try:
                    decoded_content = base64.b64decode(clean_content).decode(encoding)
                    print(f"检测到Base64编码，使用{encoding}解码成功")
                    
                    # 处理HTML实体
                    if '&nbsp;' in decoded_content or '&amp;' in decoded_content:
                        decoded_content = html.unescape(decoded_content)
                        decoded_content = decoded_content.replace('&nbsp;', ' ')
                        print("已处理HTML实体")
                    
                    return decoded_content
                except:
                    continue
            else:
                print("邮件内容解码失败，保持原样")
                
        except Exception as e:
            print(f"邮件解码过程出错: {e}")
    
    return content


def parse_email_order_info(email_content: str) -> Dict:
    """解析邮件中的订单信息"""
    try:
        print("正在解析邮件订单信息...")
        
        # 提取订单日期
        order_date = None
        date_patterns = [
            r'订单日期[：:]\s*(\d{4}-\d{2}-\d{2})',
            r'訂單日期[：:]\s*(\d{4}-\d{2}-\d{2})',
            r'日期[：:]\s*(\d{4}-\d{2}-\d{2})',
            r'(\d{4}-\d{2}-\d{2})'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, email_content)
            if match:
                order_date = validate_date_format(match.group(1))
                break
        
        # 提取客户信息
        customer_info = extract_customer_info(email_content)
        
        result = {
            "order_date": order_date,
            "customer_code": customer_info['customer_code'],
            "customer_name": customer_info['customer_name']
        }
        
        # print(f"解析到的订单信息:")
        # print(f"   订单日期: {order_date}")
        # print(f"   客户代号: {customer_info['customer_code']}")
        # print(f"   客户名称: {customer_info['customer_name']}")
        
        print_debug_info("parse_email_order_info", result, "邮件订单信息解析")
        return result
        
    except Exception as e:
        print(f"解析订单信息失败: {e}")
        error_result = {
            "order_date": None,
            "customer_code": '',
            "customer_name": ''
        }
        print_debug_info("parse_email_order_info", error_result, f"解析失败: {e}")
        return error_result


def extract_items_from_email_text(email_content: str) -> List[Dict]:
    """从邮件文本中提取商品项目"""
    print("正在从邮件文本中提取商品项目...")
    
    items = []
    
    # 针对邮件格式的商品行模式（无空格分隔）
    item_patterns = [
        # 最优格式：项次+品号+品名+数量+单位（不要求后续数字）
        r'(\d+)([A-Z]\d{6})([^\d]+?)(\d+)([\u4e00-\u9fff]{1,3}|KG|kg)',
        # 带空格的标准格式
        r'(\d+)\s+([A-Z]\d{6})\s+([^\d\s]+?)\s+(\d+)\s+([\u4e00-\u9fff]{1,3}|KG|kg)',
        # 简单格式：品名+数量+单位
        r'([^\d\s]+?)\s+(\d+)\s*([\u4e00-\u9fff]{1,3}|KG|kg)(?=\s|$)'
    ]
    
    lines = email_content.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line or len(line) < 3:
            continue
            
        # 跳过标题行和非商品行
        if any(keyword in line for keyword in ['项次', '品号', '品名', '数量', '单位', '小计', '总金额', '客户', '订单', '邮件']):
            continue
        
        # 尝试匹配不同的模式
        for pattern in item_patterns:
            match = re.search(pattern, line)
            if match:
                groups = match.groups()
                
                if len(groups) >= 7:  # 完整格式（包含单价小计）
                    item_no, product_code, product_name, quantity, unit, price, total = groups
                    items.append({
                        'item_no': item_no,
                        'product_code': product_code,
                        'product_name': clean_text(product_name),
                        'quantity': quantity,
                        'unit': unit,
                        'full_row': [item_no, product_code, product_name, quantity, unit, price, total]
                    })
                elif len(groups) >= 5:  # 标准格式
                    item_no, product_code, product_name, quantity, unit = groups[:5]
                    items.append({
                        'item_no': item_no,
                        'product_code': product_code,
                        'product_name': clean_text(product_name),
                        'quantity': quantity,
                        'unit': unit,
                        'full_row': [item_no, product_code, product_name, quantity, unit]
                    })
                elif len(groups) >= 3:  # 简化格式
                    product_name, quantity, unit = groups[:3]
                    items.append({
                        'item_no': str(len(items) + 1),
                        'product_code': '',
                        'product_name': clean_text(product_name),
                        'quantity': quantity,
                        'unit': unit,
                        'full_row': [str(len(items) + 1), '', product_name, quantity, unit]
                    })
                break
    
    print(f"从邮件中提取到 {len(items)} 个商品项目")
    print_debug_info("extract_items_from_email_text", items, f"提取项目数: {len(items)}")
    
    return items


def process_email_with_bge_rag(email_address: str, password: str, embedding_db, 
                              sender_email: str = None, date_str: str = None, 
                              top_k: int = 5) -> List[Dict]:
    """处理邮件订单，使用BGE-RAG匹配（模块化版本）"""
    
    if sender_email is None:
        sender_email = email_address  # 默认搜索自己发送的邮件
    
    # 1. 连接邮箱
    mail = connect_to_email(email_address, password)
    if not mail:
        email_type = "Gmail" if "@gmail.com" in email_address else "QQ邮箱" if "@qq.com" in email_address else "邮箱"
        error_result = [{"error": f"无法连接到{email_type}"}]
        print_debug_info("process_email_with_bge_rag", error_result, f"邮箱连接失败: {email_address}")
        return error_result
    
    try:
        # 2. 搜索邮件
        email_ids = search_order_emails(mail, sender_email, date_str)
        
        if not email_ids:
            no_email_result = [{"error": f"未找到匹配的订单邮件 (发送方: {sender_email}, 日期: {date_str or '今天'})"}]
            print_debug_info("process_email_with_bge_rag", no_email_result, "未找到邮件")
            return no_email_result
        
        # 3. 处理最新的邮件
        latest_email_id = email_ids[-1]  # 取最新的一封
        email_data = extract_email_content(mail, latest_email_id)
        
        if "error" in email_data:
            print_debug_info("process_email_with_bge_rag", [email_data], "邮件内容提取失败")
            return [email_data]
        
        print(f"邮件内容预览 (前200字符):")
        print(email_data["content"][:200] + "..." if len(email_data["content"]) > 200 else email_data["content"])
        
        # 4. 解析订单信息
        order_info = parse_email_order_info(email_data["content"])
        
        # 5. 提取商品项目
        items = extract_items_from_email_text(email_data["content"])
        
        if not items:
            no_items_result = [{"error": "邮件中未找到商品信息"}]
            print_debug_info("process_email_with_bge_rag", no_items_result, "邮件无商品信息")
            return no_items_result
        
        # 6. 使用BGE匹配器处理（复用模块化功能）
        matched_results = process_items_with_bge_matching(
            items, embedding_db,
            source_type='email',
            model_used='邮件解析',
            order_info=order_info,
            top_k=top_k
        )
        
        print_debug_info("process_email_with_bge_rag", matched_results, f"邮件处理完成: {email_address}")
        return matched_results
        
    finally:
        # 关闭连接
        try:
            mail.close()
            mail.logout()
            print("🔌 邮箱连接已关闭")
        except:
            pass


if __name__ == "__main__":
    # 测试代码
    print("邮件订单处理器（模块化版本）测试")
