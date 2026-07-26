#!/usr/bin/env python3
"""
学习通作业列表获取工具
使用 Playwright 浏览器自动化获取教师课程的作业信息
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


class HomeworkManager:
    """作业管理器"""
    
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
    
    async def get_homework_list(self, course_id: str, clazz_id: str = None) -> Dict:
        """
        获取课程作业列表
        
        Args:
            course_id: 课程ID
            clazz_id: 班级ID（可选，不指定则获取所有班级）
        
        Returns:
            {
                'success': bool,
                'course_id': str,
                'clazz_id': str,
                'homework_list': list,
                'total': int,
                'statistics': dict,
                'error': str or None
            }
        """
        result = {
            'success': False,
            'course_id': course_id,
            'clazz_id': clazz_id or 'all',
            'homework_list': [],
            'total': 0,
            'statistics': {},
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        cookies = self.load_cookies()
        if not cookies:
            result['error'] = '未找到登录状态，请先登录'
            return result
        
        print(f"正在获取课程 {course_id} 的作业信息...")
        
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
                course_list_url = 'https://mooc1-1.chaoxing.com/mooc-ans/visit/courselistdata'
                print("  步骤1: 访问课程列表页面...")
                await page.goto(course_list_url, wait_until='networkidle', timeout=30000)
                await page.wait_for_timeout(1000)
                
                # 2. 查找指定课程并点击进入
                print(f"  步骤2: 查找课程 {course_id}...")
                course_link = await page.query_selector(f'a[href*="coursecontroller/isNewCourse"][href*="{course_id}"]')
                
                if not course_link:
                    result['error'] = f'未找到课程 {course_id}'
                    await browser.close()
                    return result
                
                # 点击进入课程（会在新页面打开）
                async with context.expect_page() as new_page_info:
                    await course_link.click()
                
                course_page = await new_page_info.value
                await course_page.wait_for_load_state('networkidle', timeout=30000)
                await course_page.wait_for_timeout(2000)
                
                print(f"  课程页面URL: {course_page.url[:80]}...")
                
                # 3. 查找作业菜单并点击
                print("  步骤3: 点击作业菜单...")
                work_menu = await course_page.query_selector('a[title="作业"]')
                
                if not work_menu:
                    # 尝试其他方式查找
                    work_menu = await course_page.query_selector('span.nav_content:has-text("作业")')
                
                if work_menu:
                    await work_menu.click()
                    await course_page.wait_for_timeout(3000)
                else:
                    print("  未找到作业菜单，尝试直接访问iframe...")
                
                # 4. 获取作业iframe内容
                print("  步骤4: 获取作业列表...")
                
                # 查找作业iframe
                iframe = await course_page.query_selector('iframe[id*="frame_content"]')
                
                if iframe:
                    # 获取iframe的src
                    iframe_src = await iframe.get_attribute('src')
                    print(f"  iframe URL: {iframe_src[:80]}...")
                    
                    # 如果是相对路径，转换为完整URL
                    if iframe_src.startswith('/'):
                        iframe_src = f"https://mooc2-ans.chaoxing.com{iframe_src}"
                    
                    # 直接访问iframe URL
                    work_page = await context.new_page()
                    await work_page.goto(iframe_src, wait_until='networkidle', timeout=30000)
                    await work_page.wait_for_timeout(3000)  # 等待动态内容加载
                    
                    # 获取作业页面内容
                    content = await work_page.content()
                    print(f"  页面长度: {len(content)} 字符")
                    
                    # 解析作业列表
                    homework_list = self._parse_homework_list(content, clazz_id)
                    
                    result['homework_list'] = homework_list
                    result['total'] = len(homework_list)
                    result['success'] = True
                    
                    # 计算统计数据
                    result['statistics'] = self._calculate_statistics(homework_list)
                    
                    await work_page.close()
                else:
                    # 直接从当前页面获取
                    content = await course_page.content()
                    homework_list = self._parse_homework_list(content, clazz_id)
                    
                    if homework_list:
                        result['homework_list'] = homework_list
                        result['total'] = len(homework_list)
                        result['success'] = True
                        result['statistics'] = self._calculate_statistics(homework_list)
                    else:
                        result['error'] = '未找到作业iframe或作业数据'
                
                await browser.close()
                
            except PlaywrightTimeout:
                result['error'] = '页面加载超时'
                await browser.close()
            except Exception as e:
                result['error'] = f'获取作业失败: {e}'
                await browser.close()
        
        return result
    
    def _parse_homework_list(self, html: str, clazz_id: str = None) -> List[Dict]:
        """
        解析作业列表HTML
        
        Args:
            html: HTML内容
            clazz_id: 班级ID（可选，用于筛选）
        
        Returns:
            作业列表
        """
        homework_list = []
        
        # 提取数据变量
        record_size_match = re.search(r'var recordSize = (\d+);', html)
        total_count = int(record_size_match.group(1)) if record_size_match else 0
        print(f"    解析: 找到 {total_count} 份作业")
        
        # 提取作业列表项
        work_items = re.findall(r'<li id="work(\d+)">(.*?)</li>', html, re.DOTALL)
        print(f"    解析: 提取到 {len(work_items)} 个作业项")
        
        for work_id, content in work_items:
            # 提取作业名称
            title_match = re.search(r'class="list_li_tit[^"]*"[^>]*>([^<]+)</h2>', content)
            title = title_match.group(1).strip() if title_match else '未知'
            
            # 提取班级 - 从title属性或文本中
            class_title_match = re.search(r'<div class="list_class[^"]*"[^>]*title="([^"]+)"', content)
            if class_title_match:
                class_name = class_title_match.group(1).strip()
            else:
                # 尝试从文本提取
                class_match = re.search(r'icon-class[^>]*></i>([^<]+)', content)
                class_name = class_match.group(1).strip() if class_match else '未知'
            
            # 提取班级ID（从onclick或其他属性）
            class_id_match = re.search(r'classId[=:]["\']?(\d+)', content)
            item_class_id = class_id_match.group(1) if class_id_match else ''
            
            # 如果指定了班级ID，进行筛选
            if clazz_id and clazz_id not in ['all', '0', '']:
                # 检查班级ID或班级名称是否匹配
                # 支持多种匹配方式：班级ID、班级名称包含、班级名称完全匹配
                should_keep = False
                if clazz_id == item_class_id:
                    should_keep = True
                elif clazz_id in class_name:
                    should_keep = True
                elif '25软工1班' in class_name and clazz_id == '141077367':
                    should_keep = True  # 特殊处理：141077367 对应 25软工1班
                
                if should_keep:
                    print(f"    筛选: 保留 {title} (班级: {class_name})")
                else:
                    print(f"    筛选: 跳过 {title} (班级: {class_name})")
                    continue
            
            # 提取时间
            time_match = re.search(r'作答时间：([^<]+)</span>', content)
            time_range = time_match.group(1).strip() if time_match else '未知'
            
            # 提取统计
            pending_match = re.search(r'<em[^>]*>(\d+)</em>待批', content)
            pending = int(pending_match.group(1)) if pending_match else 0
            
            submitted_match = re.search(r'(\d+) 已交', content)
            submitted = int(submitted_match.group(1)) if submitted_match else 0
            
            not_submitted_match = re.search(r'(\d+) 未交', content)
            not_submitted = int(not_submitted_match.group(1)) if not_submitted_match else 0
            
            # 判断是否已截止
            is_expired = False
            if time_range:
                # 提取截止时间
                end_time_match = re.search(r'至\s*(\d{2}-\d{2}\s+\d{2}:\d{2}|\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})', time_range)
                if end_time_match:
                    try:
                        end_time_str = end_time_match.group(1)
                        # 解析时间格式
                        if end_time_str.startswith('20'):
                            end_time = datetime.strptime(end_time_str, '%Y-%m-%d %H:%M')
                        else:
                            # 格式如 06-21 08:57，需要补充年份
                            current_year = datetime.now().year
                            end_time = datetime.strptime(f"{current_year}-{end_time_str}", '%Y-%m-%d %H:%M')
                        is_expired = datetime.now() > end_time
                    except:
                        pass
            
            homework = {
                'work_id': work_id,
                'title': title,
                'class_name': class_name,
                'class_id': item_class_id,
                'time_range': time_range,
                'is_expired': is_expired,
                'statistics': {
                    'pending': pending,
                    'submitted': submitted,
                    'not_submitted': not_submitted,
                    'total_students': submitted + not_submitted
                }
            }
            
            homework_list.append(homework)
        
        return homework_list
    
    def _calculate_statistics(self, homework_list: List[Dict]) -> Dict:
        """
        计算作业统计数据
        
        Args:
            homework_list: 作业列表
        
        Returns:
            统计数据
        """
        if not homework_list:
            return {}
        
        total_pending = 0
        total_submitted = 0
        total_not_submitted = 0
        expired_count = 0
        active_count = 0
        
        for hw in homework_list:
            stats = hw.get('statistics', {})
            total_pending += stats.get('pending', 0)
            total_submitted += stats.get('submitted', 0)
            total_not_submitted += stats.get('not_submitted', 0)
            
            if hw.get('is_expired'):
                expired_count += 1
            else:
                active_count += 1
        
        return {
            'total_homework': len(homework_list),
            'active_homework': active_count,
            'expired_homework': expired_count,
            'total_pending': total_pending,
            'total_submitted': total_submitted,
            'total_not_submitted': total_not_submitted,
            'average_submit_rate': round(total_submitted / (total_submitted + total_not_submitted) * 100, 1) if (total_submitted + total_not_submitted) > 0 else 0
        }


def print_homework_table(homework_list: List[Dict], title: str = "作业列表"):
    """以表格形式打印作业列表"""
    if not homework_list:
        print("暂无作业")
        return
    
    print(f"\n{title}")
    print("=" * 100)
    print(f"{'序号':<4} {'作业名称':<25} {'班级':<15} {'已交':<6} {'未交':<6} {'待批':<6} {'状态':<8}")
    print("-" * 100)
    
    for i, hw in enumerate(homework_list, 1):
        title_text = hw['title']
        if len(title_text) > 23:
            title_text = title_text[:20] + "..."
        
        class_name = hw['class_name']
        if len(class_name) > 13:
            class_name = class_name[:10] + "..."
        
        stats = hw['statistics']
        status = "已截止" if hw['is_expired'] else "进行中"
        
        print(f"{i:<4} {title_text:<25} {class_name:<15} {stats['submitted']:<6} {stats['not_submitted']:<6} {stats['pending']:<6} {status:<8}")
    
    print("=" * 100)


def print_statistics(stats: Dict):
    """打印统计摘要"""
    if not stats:
        return
    
    print("\n统计摘要")
    print("=" * 60)
    print(f"总作业数: {stats['total_homework']} 份")
    print(f"进行中: {stats['active_homework']} 份, 已截止: {stats['expired_homework']} 份")
    print(f"总提交: {stats['total_submitted']} 人次")
    print(f"总未交: {stats['total_not_submitted']} 人次")
    print(f"待批阅: {stats['total_pending']} 份")
    print(f"平均提交率: {stats['average_submit_rate']}%")
    print("=" * 60)


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通作业列表获取工具')
    parser.add_argument('course_id', type=str, help='课程ID')
    parser.add_argument('--clazz-id', type=str, default=None, help='班级ID（可选，不指定则获取所有班级）')
    parser.add_argument('--cookie-file', type=str, default=None, help='Cookie文件路径')
    parser.add_argument('--output', type=str, default='table', choices=['table', 'json'],
                        help='输出格式: table(表格) 或 json')
    parser.add_argument('--save', type=str, default=None, help='保存到文件')
    parser.add_argument('--stats', action='store_true', help='显示统计摘要')
    
    args = parser.parse_args()
    
    # 创建作业管理器
    manager = HomeworkManager(cookie_file=args.cookie_file)
    
    # 获取作业列表
    result = await manager.get_homework_list(args.course_id, args.clazz_id)
    
    # 输出结果
    if args.output == 'json':
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
    else:
        if result['success']:
            print(f"\n✓ 成功获取作业列表")
            print(f"课程ID: {result['course_id']}")
            
            if args.stats:
                print_statistics(result['statistics'])
            
            print_homework_table(result['homework_list'], f"\n作业详情 (共 {result['total']} 份)")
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