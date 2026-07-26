#!/usr/bin/env python3
"""
学习通作业题目详情获取工具
使用 Playwright 浏览器自动化获取作业的题目、答案、解析等详细信息
"""

import asyncio
import json
import re
import sys
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

try:
    from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout
except ImportError:
    print("请先安装 playwright: pip install playwright")
    print("然后运行: playwright install chromium")
    sys.exit(1)


class HomeworkQuestionManager:
    """作业题目管理器"""
    
    def __init__(self, cookie_file: str = None):
        if cookie_file is None:
            cookie_file = str(Path.home() / ".chaoxing" / "cookies.json")
        self.cookie_file = Path(cookie_file)
    
    def load_cookies(self) -> List[Dict]:
        """加载保存的cookies"""
        if not self.cookie_file.exists():
            return []
        
        try:
            with open(self.cookie_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"加载cookies失败: {e}")
            return []
    
    async def get_homework_questions(self, course_id: str, work_id: str = None) -> Dict:
        """
        获取作业题目详情
        
        Args:
            course_id: 课程ID
            work_id: 作业ID（可选，如不指定则获取最新的作业）
        
        Returns:
            {
                'success': bool,
                'course_id': str,
                'work_id': str,
                'work_title': str,
                'questions': list,
                'total_questions': int,
                'error': str or None
            }
        """
        result = {
            'success': False,
            'course_id': course_id,
            'work_id': work_id,
            'work_title': '',
            'questions': [],
            'total_questions': 0,
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        cookies = self.load_cookies()
        if not cookies:
            result['error'] = '未找到登录状态，请先登录'
            return result
        
        print(f"正在获取课程 {course_id} 的作业题目...")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context()
            
            # 添加cookies
            await context.add_cookies([
                {
                    'name': c['name'],
                    'value': c['value'],
                    'domain': c.get('domain', '.chaoxing.com'),
                    'path': c.get('path', '/')
                }
                for c in cookies
            ])
            
            page = await context.new_page()
            
            try:
                # 1. 访问课程列表页面
                print("  步骤1: 访问课程列表...")
                await page.goto('https://mooc1-1.chaoxing.com/mooc-ans/visit/courselistdata', 
                               wait_until='networkidle', timeout=30000)
                await page.wait_for_timeout(1000)
                
                # 2. 查找并点击指定课程
                print(f"  步骤2: 进入课程 {course_id}...")
                course_link = await page.query_selector(f'a[href*="coursecontroller/isNewCourse"][href*="{course_id}"]')
                
                if not course_link:
                    result['error'] = f'未找到课程 {course_id}'
                    await browser.close()
                    return result
                
                # 点击进入课程（新页面）
                async with context.expect_page() as new_page_info:
                    await course_link.click()
                
                course_page = await new_page_info.value
                await course_page.wait_for_load_state('networkidle', timeout=30000)
                await course_page.wait_for_timeout(2000)
                
                print(f"  课程页面: {course_page.url[:60]}...")
                
                # 3. 点击作业菜单
                print("  步骤3: 点击作业菜单...")
                work_menu = await course_page.query_selector('a[title="作业"]')
                
                if not work_menu:
                    result['error'] = '未找到作业菜单'
                    await browser.close()
                    return result
                
                await work_menu.click()
                await course_page.wait_for_timeout(3000)
                
                # 4. 获取作业iframe并访问
                print("  步骤4: 获取作业列表...")
                iframe = await course_page.query_selector('iframe[id*="frame_content"]')
                
                if not iframe:
                    result['error'] = '未找到作业iframe'
                    await browser.close()
                    return result
                
                iframe_src = await iframe.get_attribute('src')
                if iframe_src.startswith('/'):
                    iframe_src = f'https://mooc2-ans.chaoxing.com{iframe_src}'
                
                print(f"  iframe URL: {iframe_src[:60]}...")
                
                # 在新页面访问作业列表
                work_list_page = await context.new_page()
                await work_list_page.goto(iframe_src, wait_until='networkidle', timeout=30000)
                await work_list_page.wait_for_timeout(3000)
                
                # 5. 如果指定了work_id，找到对应作业；否则点击第一个作业
                print("  步骤5: 选择作业查看详情...")
                
                if work_id:
                    # 根据work_id查找作业
                    work_item = await work_list_page.query_selector(f'li[id="work{work_id}"] h2.list_li_tit')
                    if not work_item:
                        # 尝试通过作业标题查找
                        work_item = await work_list_page.query_selector(f'h2.list_li_tit')
                        print(f"    未找到作业ID {work_id}，将获取第一个作业")
                else:
                    # 获取第一个作业
                    work_item = await work_list_page.query_selector('h2.list_li_tit')
                
                if not work_item:
                    result['error'] = '未找到任何作业'
                    await work_list_page.close()
                    await browser.close()
                    return result
                
                # 获取作业标题
                work_title = await work_item.text_content()
                work_title = work_title.strip()
                result['work_title'] = work_title
                print(f"    作业标题: {work_title}")
                
                # 点击作业查看详情（在新页面打开）
                async with context.expect_page() as detail_page_info:
                    await work_item.click()
                
                detail_page = await detail_page_info.value
                await detail_page.wait_for_load_state('networkidle', timeout=30000)
                await detail_page.wait_for_timeout(2000)
                
                print(f"  步骤6: 解析作业详情...")
                print(f"    详情页面URL: {detail_page.url[:70]}...")
                
                # 获取页面内容
                content = await detail_page.content()
                
                # 解析题目
                questions = await self._parse_questions(detail_page)
                
                result['questions'] = questions
                result['total_questions'] = len(questions)
                result['success'] = True
                
                # 获取实际的work_id（从URL参数）
                url_match = re.search(r'id=(\d+)', detail_page.url)
                if url_match:
                    result['work_id'] = url_match.group(1)
                
                # 获取workId参数（加密ID）
                work_id_enc_match = re.search(r'workId=([a-f0-9]+)', detail_page.url)
                if work_id_enc_match:
                    result['work_id_enc'] = work_id_enc_match.group(1)
                
                await detail_page.close()
                await work_list_page.close()
                await browser.close()
                
            except PlaywrightTimeout:
                result['error'] = '页面加载超时'
                await browser.close()
            except Exception as e:
                result['error'] = f'获取作业题目失败: {e}'
                await browser.close()
        
        return result
    
    async def _parse_questions(self, page) -> List[Dict]:
        """
        解析作业页面中的题目
        
        Args:
            page: Playwright页面对象
        
        Returns:
            题目列表
        """
        questions = []
        
        # 获取页面内容用于精确解析
        content = await page.content()
        
        # 提取题型区域
        type_pattern = r'<div class="typeDiv">(.*?)</div>\s*</div>'
        type_matches = re.findall(type_pattern, content, re.DOTALL)
        
        if not type_matches:
            print("    尝试备用解析方式...")
            # 备用方式：直接查找题型
            type_pattern2 = r'<h2 class="title">([^<]+)</h2>\s*<div class="stem_con[^"]*">(.*?)</div>\s*<div class="answerDiv[^"]*">(.*?)</div>'
            type_matches2 = re.findall(type_pattern2, content, re.DOTALL)
            
            if type_matches2:
                type_matches = type_matches2
        
        if not type_matches:
            # 尝试使用CSS选择器
            type_divs = await page.query_selector_all('div.typeDiv')
            print(f"    找到 {len(type_divs)} 个题目类型区域")
            
            for type_div in type_divs:
                type_html = await type_div.inner_html()
                type_matches.append(type_html)
        
        if not type_matches:
            print("    未找到题目区域")
            return questions
        
        print(f"    解析到 {len(type_matches)} 个题型区域")
        
        for type_content in type_matches:
            # 解析题型标题
            type_title_match = re.search(r'<h2 class="title">([^<]+)</h2>', type_content)
            if type_title_match:
                type_title = type_title_match.group(1).strip()
                # 解析题型信息（如"一.其它（共1题,100.0分）"）
                type_match = re.match(r'([一二三四五六七八九十]+)\.([^\(]+)\（共(\d+)题[，,]([\d\.]+)分\）', type_title)
                if type_match:
                    question_type = {
                        'section': type_match.group(1),  # 如"一"
                        'type_name': type_match.group(2).strip(),  # 如"其它"
                        'count': int(type_match.group(3)),  # 如1
                        'total_score': float(type_match.group(4)),  # 如100.0
                    }
                else:
                    # 清理换行符
                    clean_title = type_title.replace('\n', '')
                    question_type = {
                        'section': clean_title.split('.')[0] if '.' in clean_title else '',
                        'type_name': clean_title,
                        'count': 1,
                        'total_score': 100.0
                    }
            else:
                question_type = {
                    'section': '',
                    'type_name': '未知',
                    'count': 1,
                    'total_score': 0
                }
            
            # 解析题目内容
            stem_match = re.search(r'<div class="stem_con[^"]*">(.*?)</div>', type_content, re.DOTALL)
            if stem_match:
                stem_html = stem_match.group(1)
                # 提取题号
                number_match = re.match(r'(\d+)\.', stem_html.strip())
                if number_match:
                    question_number = int(number_match.group(1))
                    stem_html = re.sub(r'^\d+\.\s*', '', stem_html)
                else:
                    question_number = 1
                
                # 清理HTML标签，提取纯文本
                stem_text = re.sub(r'<[^>]+>', ' ', stem_html)
                stem_text = stem_text.strip()
                # 清理多余空白
                stem_text = re.sub(r'\s+', ' ', stem_text)
                
                question_data = {
                    'number': question_number,
                    'section': question_type.get('section', ''),
                    'type': question_type.get('type_name', ''),
                    'content': stem_text,
                    'score': question_type.get('total_score', 0) / question_type.get('count', 1) if question_type.get('count', 1) > 0 else 0,
                }
                
                # 解析答案
                answer_match = re.search(r'<div class="answer_tit[^"]*">.*?<div class="p_wid1000 fl">(.*?)</div>', type_content, re.DOTALL)
                if answer_match:
                    answer_html = answer_match.group(1)
                    answer_text = re.sub(r'<[^>]+>', ' ', answer_html)
                    answer_text = answer_text.strip()
                    answer_text = re.sub(r'\s+', ' ', answer_text)
                    if answer_text:
                        question_data['answer'] = answer_text
                
                # 解析答案解析
                analysis_match = re.search(r'答案解析[：:]\s*</span>\s*<div class="answer1050[^"]*">(.*?)</div>', type_content, re.DOTALL)
                if analysis_match:
                    analysis_html = analysis_match.group(1)
                    analysis_text = re.sub(r'<[^>]+>', ' ', analysis_html)
                    analysis_text = analysis_text.strip()
                    if analysis_text:
                        question_data['analysis'] = analysis_text
                
                # 解析难度
                difficulty_match = re.search(r'难度[：:]\s*</span>\s*<div class="answer1050[^"]*">\s*([\d\.]+)\s*\(([^\)]+)\)', type_content)
                if difficulty_match:
                    question_data['difficulty'] = {
                        'value': float(difficulty_match.group(1)),
                        'level': difficulty_match.group(2)  # 如"易"
                    }
                
                # 解析知识点
                knowledge_match = re.search(r'知识点[：:]\s*</span>\s*<div class="answer1050[^"]*">(.*?)</div>', type_content, re.DOTALL)
                if knowledge_match:
                    knowledge_html = knowledge_match.group(1)
                    knowledge_text = re.sub(r'<[^>]+>', ' ', knowledge_html)
                    knowledge_text = knowledge_text.strip()
                    if knowledge_text:
                        question_data['knowledge_point'] = knowledge_text
                
                questions.append(question_data)
        
        return questions


def print_questions_table(questions: List[Dict], work_title: str = "作业题目"):
    """以表格形式打印题目列表"""
    if not questions:
        print("暂无题目")
        return
    
    print(f"\n{work_title}")
    print("=" * 100)
    
    # 按题型分组显示
    current_section = ''
    
    for idx, q in enumerate(questions, 1):
        # 如果是新题型，显示题型标题
        if q.get('section') and q.get('section') != current_section:
            current_section = q.get('section')
            print(f"\n【{q.get('section')}. {q.get('type')}】 共 {len([x for x in questions if x.get('type') == q.get('type')])} 题")
            print("-" * 100)
        
        # 显示题目内容（截断过长内容）
        content = q.get('content', '')
        if len(content) > 60:
            content = content[:57] + "..."
        
        print(f"\n题目 {q.get('number', idx)}:")
        print(f"  内容: {content}")
        
        if q.get('answer'):
            answer = q.get('answer')
            if len(answer) > 50:
                answer = answer[:47] + "..."
            print(f"  答案: {answer}")
        
        if q.get('score'):
            print(f"  分值: {q.get('score')}分")
        
        if q.get('difficulty'):
            print(f"  难度: {q.get('difficulty', {}).get('value')} ({q.get('difficulty', {}).get('level')})")
        
        if q.get('knowledge_point'):
            kp = q.get('knowledge_point')
            if len(kp) > 30:
                kp = kp[:27] + "..."
            print(f"  知识点: {kp}")
    
    print("\n" + "=" * 100)


def print_questions_summary(questions: List[Dict]):
    """打印题目统计摘要"""
    if not questions:
        return
    
    print("\n题目统计摘要")
    print("=" * 60)
    
    # 统计题型分布
    type_count = {}
    total_score = 0
    
    for q in questions:
        type_name = q.get('type', '未知')
        if type_name not in type_count:
            type_count[type_name] = 0
        type_count[type_name] += 1
        total_score += q.get('score', 0)
    
    print(f"总题数: {len(questions)} 题")
    print(f"总分: {total_score} 分")
    print("\n题型分布:")
    for type_name, count in type_count.items():
        print(f"  {type_name}: {count} 题")
    
    # 统计难度分布
    difficulty_count = {}
    for q in questions:
        if q.get('difficulty'):
            level = q.get('difficulty').get('level', '未知')
            if level not in difficulty_count:
                difficulty_count[level] = 0
            difficulty_count[level] += 1
    
    if difficulty_count:
        print("\n难度分布:")
        for level, count in difficulty_count.items():
            print(f"  {level}: {count} 题")
    
    print("=" * 60)


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通作业题目详情获取工具')
    parser.add_argument('course_id', type=str, help='课程ID')
    parser.add_argument('--work-id', type=str, default=None, help='作业ID（可选，不指定则获取第一个作业）')
    parser.add_argument('--cookie-file', type=str, default=None, help='Cookie文件路径')
    parser.add_argument('--output', type=str, default='table', choices=['table', 'json'],
                        help='输出格式: table(表格) 或 json')
    parser.add_argument('--save', type=str, default=None, help='保存到文件')
    parser.add_argument('--summary', action='store_true', help='显示统计摘要')
    
    args = parser.parse_args()
    
    # 创建作业题目管理器
    manager = HomeworkQuestionManager(cookie_file=args.cookie_file)
    
    # 获取作业题目
    result = await manager.get_homework_questions(args.course_id, args.work_id)
    
    # 输出结果
    if args.output == 'json':
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
    else:
        if result['success']:
            print(f"\n✓ 成功获取作业题目")
            print(f"课程ID: {result['course_id']}")
            print(f"作业ID: {result['work_id']}")
            print(f"作业标题: {result['work_title']}")
            
            if args.summary:
                print_questions_summary(result['questions'])
            
            print_questions_table(result['questions'], result['work_title'])
        else:
            print(f"\n✗ 获取失败: {result['error']}")
            print("\n请先登录:")
            print("  python chaoxing_qr_login.py")
    
    # 保存到文件
    if args.save:
        with open(args.save, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"\n✓ 已保存到 {args.save}")
    
    # 返回退出码
    sys.exit(0 if result['success'] else 1)


if __name__ == "__main__":
    asyncio.run(main())