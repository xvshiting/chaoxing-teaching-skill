#!/usr/bin/env python3
"""
学习通课程完整信息获取工具
获取课程页面所有菜单的信息（考试、作业、统计、资料、通知等）
使用 Playwright 自动化操作浏览器
"""

import asyncio
import json
import re
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

try:
    from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout
except ImportError:
    print("请先安装 playwright: pip install playwright")
    print("然后运行: playwright install chromium")
    sys.exit(1)


class CourseFullInfoManager:
    """课程完整信息管理器"""
    
    # 课程页面的主要菜单项
    MENU_ITEMS = [
        '考试', '作业', '统计', '资料', '通知', '讨论', '题库',
        '章节', '课件', '教案', '班级活动', '课程图谱', 'AI知识库'
    ]
    
    def __init__(self, cookie_file: str = None):
        if cookie_file is None:
            cookie_file = str(Path.home() / ".chaoxing" / "cookies.json")
        self.cookie_file = Path(cookie_file)
    
    def load_cookies(self) -> list:
        """加载保存的cookies"""
        if not self.cookie_file.exists():
            return []
        
        try:
            with open(self.cookie_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"加载cookies失败: {e}")
            return []
    
    async def get_course_full_info(self, course_id: str, menus: List[str] = None, headless: bool = True) -> dict:
        """
        获取课程完整信息
        
        Args:
            course_id: 课程ID
            menus: 要获取的菜单列表（默认获取所有）
            headless: 是否无头模式
        
        Returns:
            {
                'success': bool,
                'course_id': str,
                'menus': dict,
                'error': str or None
            }
        """
        if menus is None:
            menus = self.MENU_ITEMS
        
        result = {
            'success': False,
            'course_id': course_id,
            'menus': {},
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        cookies = self.load_cookies()
        if not cookies:
            result['error'] = '未找到登录状态，请先登录'
            return result
        
        print(f"正在获取课程 {course_id} 的完整信息...")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=headless)
            context = await browser.new_context(viewport={'width': 1920, 'height': 1080})
            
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
                # 1. 访问课程列表
                print("  步骤1: 访问课程列表...")
                await page.goto(
                    'https://mooc1-1.chaoxing.com/mooc-ans/visit/courselistdata',
                    wait_until='networkidle',
                    timeout=30000
                )
                await page.wait_for_timeout(2000)
                
                # 2. 点击课程
                print(f"  步骤2: 进入课程...")
                course_link = await page.query_selector(
                    f'a[href*="coursecontroller/isNewCourse"][href*="{course_id}"]'
                )
                
                if not course_link:
                    result['error'] = f'未找到课程 {course_id}'
                    await browser.close()
                    return result
                
                await course_link.click()
                await page.wait_for_timeout(5000)
                
                # 获取最新页面
                pages = context.pages
                course_page = pages[-1]
                await course_page.wait_for_load_state('networkidle', timeout=30000)
                
                # 3. 遍历各个菜单获取信息
                print(f"  步骤3: 获取各个菜单信息...")
                
                for menu_name in menus:
                    print(f"    - {menu_name}...")
                    menu_info = await self._get_menu_info(course_page, menu_name, context)
                    result['menus'][menu_name] = menu_info
                    await course_page.wait_for_timeout(1000)
                
                result['success'] = True
                print("  ✓ 成功获取所有菜单信息")
                
                await browser.close()
                
            except PlaywrightTimeout:
                result['error'] = '页面加载超时'
                print("  ✗ 页面加载超时")
                await browser.close()
            except Exception as e:
                result['error'] = f'获取失败: {e}'
                print(f"  ✗ 错误: {e}")
                import traceback
                traceback.print_exc()
                await browser.close()
        
        return result
    
    async def _get_menu_info(self, course_page, menu_name: str, context) -> Dict:
        """获取指定菜单的信息"""
        menu_info = {
            'items': [],
            'total': 0,
            'url': '',
            'error': None
        }
        
        try:
            # 点击菜单
            menu_elem = await course_page.query_selector(f'a[title="{menu_name}"]')
            
            if not menu_elem:
                menu_info['error'] = f'未找到{menu_name}菜单'
                return menu_info
            
            await menu_elem.click()
            await course_page.wait_for_timeout(3000)
            
            # 查找iframe
            iframe_elem = await course_page.query_selector('iframe[id*="frame_content"]')
            
            if iframe_elem:
                iframe_src = await iframe_elem.get_attribute('src')
                
                if iframe_src.startswith('/'):
                    iframe_src = f'https://mooc2-ans.chaoxing.com{iframe_src}'
                
                menu_info['url'] = iframe_src
                
                # 在新页面打开iframe
                menu_page = await context.new_page()
                await menu_page.goto(iframe_src, wait_until='networkidle', timeout=30000)
                await menu_page.wait_for_timeout(3000)
                
                # 提取菜单内容
                items = await self._extract_menu_items(menu_page, menu_name)
                
                menu_info['items'] = items
                menu_info['total'] = len(items)
                
                await menu_page.close()
            else:
                menu_info['error'] = '未找到iframe'
                
        except Exception as e:
            menu_info['error'] = str(e)
        
        return menu_info
    
    async def _extract_menu_items(self, page, menu_name: str) -> List[Dict]:
        """提取菜单项内容"""
        items = []
        
        try:
            # 根据不同菜单类型使用不同的提取策略
            if menu_name == '考试':
                items = await self._extract_exam_items(page)
            elif menu_name == '作业':
                items = await self._extract_homework_items(page)
            elif menu_name == '统计':
                items = await self._extract_statistics_items(page)
            elif menu_name == '资料':
                items = await self._extract_material_items(page)
            elif menu_name == '通知':
                items = await self._extract_notice_items(page)
            elif menu_name == '讨论':
                items = await self._extract_discussion_items(page)
            elif menu_name == '题库':
                items = await self._extract_question_bank_items(page)
            else:
                # 通用提取方法
                items = await self._extract_generic_items(page)
                
        except Exception as e:
            print(f"    提取{menu_name}内容失败: {e}")
        
        return items
    
    async def _extract_exam_items(self, page) -> List[Dict]:
        """提取考试列表"""
        exams = []
        
        try:
            # 等待数据加载
            await page.wait_for_timeout(8000)
            
            # 查找考试列表项
            # 考试页面通常用li显示班级/考试
            exam_items = await page.query_selector_all('li[data], li[class*="item"], li')
            
            print(f'      找到 {len(exam_items)} 个li元素')
            
            for item in exam_items[:100]:  # 检查前100个
                try:
                    text = await item.inner_text()
                    
                    # 过滤：只保留看起来像班级名称或考试名称的文本
                    if text.strip() and len(text.strip()) > 5 and len(text.strip()) < 200:
                        # 排除一些明显的非考试项
                        skip_keywords = ['新建考试', '试卷库', '监考', '全部班级', '状态', 
                                       '未开始', '进行中', '已结束', '回收站', '每页显示',
                                       '新建', '全部', '首页', '上一页', '下一页', '尾页']
                        
                        if not any(keyword in text for keyword in skip_keywords):
                            # 检查是否包含班级信息（通常包含数字、班、年级等）
                            if re.search(r'[\d班年级]', text) or re.search(r'[\u4e00-\u9fa5]{2,}[\d]+', text):
                                exams.append({
                                    'name': text.strip(),
                                    'type': 'class_or_exam'
                                })
                except:
                    continue
            
            # 如果找到了班级信息，返回
            if exams:
                print(f'      提取到 {len(exams)} 个班级/考试信息')
                return exams[:50]
            
            # 如果没找到，尝试查找其他元素
            all_items = await page.query_selector_all('div[class*="item"], span[class*="item"]')
            
            for item in all_items[:50]:
                try:
                    text = await item.inner_text()
                    if text.strip() and len(text.strip()) > 5 and len(text.strip()) < 100:
                        exams.append({
                            'name': text.strip(),
                            'type': 'general'
                        })
                except:
                    continue
                    
        except Exception as e:
            print(f"      提取考试失败: {e}")
        
        return exams[:50]
    
    async def _extract_homework_items(self, page) -> List[Dict]:
        """提取作业列表"""
        homeworks = []
        
        try:
            homework_rows = await page.query_selector_all('tr[data-id], .homework-item, li[data-id]')
            
            for row in homework_rows[:50]:
                try:
                    name_elem = await row.query_selector('.homework-name, td:nth-child(1), .name')
                    if name_elem:
                        name = await name_elem.inner_text()
                        homework_id = await row.get_attribute('data-id')
                        
                        homework_info = {
                            'name': name.strip(),
                            'homework_id': homework_id or ''
                        }
                        
                        homeworks.append(homework_info)
                except:
                    continue
                    
        except Exception as e:
            pass
        
        return homeworks
    
    async def _extract_statistics_items(self, page) -> List[Dict]:
        """提取统计数据"""
        stats = []
        
        try:
            # 统计页面通常有各种数据项
            stat_elems = await page.query_selector_all('.stat-item, .data-item, .chart-item')
            
            for elem in stat_elems[:30]:
                try:
                    text = await elem.inner_text()
                    if text.strip():
                        stats.append({
                            'content': text.strip()
                        })
                except:
                    continue
                    
        except Exception as e:
            pass
        
        return stats
    
    async def _extract_material_items(self, page) -> List[Dict]:
        """提取资料列表"""
        materials = []
        
        try:
            material_rows = await page.query_selector_all('tr[data-id], .material-item, li[data-id]')
            
            for row in material_rows[:50]:
                try:
                    name_elem = await row.query_selector('.material-name, td:nth-child(1), .name')
                    if name_elem:
                        name = await name_elem.inner_text()
                        material_id = await row.get_attribute('data-id')
                        
                        materials.append({
                            'name': name.strip(),
                            'material_id': material_id or ''
                        })
                except:
                    continue
                    
        except Exception as e:
            pass
        
        return materials
    
    async def _extract_notice_items(self, page) -> List[Dict]:
        """提取通知列表"""
        notices = []
        
        try:
            notice_rows = await page.query_selector_all('tr[data-id], .notice-item, li[data-id]')
            
            for row in notice_rows[:50]:
                try:
                    title_elem = await row.query_selector('.notice-title, td:nth-child(1), .title')
                    if title_elem:
                        title = await title_elem.inner_text()
                        notice_id = await row.get_attribute('data-id')
                        
                        notices.append({
                            'title': title.strip(),
                            'notice_id': notice_id or ''
                        })
                except:
                    continue
                    
        except Exception as e:
            pass
        
        return notices
    
    async def _extract_discussion_items(self, page) -> List[Dict]:
        """提取讨论列表"""
        discussions = []
        
        try:
            # 等待数据加载
            await page.wait_for_timeout(5000)
            
            # 查找所有li元素
            li_items = await page.query_selector_all('li')
            
            print(f'      找到 {len(li_items)} 个列表项')
            
            for item in li_items[:100]:
                try:
                    text = await item.inner_text()
                    
                    # 过滤有意义的讨论内容
                    if text.strip() and len(text.strip()) > 10 and len(text.strip()) < 500:
                        # 排除纯班级名称（通常很短且只是班级名）
                        if not re.match(r'^[\d\u4e00-\u9fa5班、]+$', text.strip()):
                            # 尝试提取标题和作者
                            lines = text.strip().split('\n')
                            
                            # 第一行通常包含作者和时间
                            first_line = lines[0] if lines else ''
                            
                            # 查找作者（通常以"老师"结尾）
                            author_match = re.search(r'([^\s]+(?:老师|同学))', first_line)
                            author = author_match.group(1) if author_match else ''
                            
                            # 查找时间
                            time_match = re.search(r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}|\d{2}-\d{2}\s+\d{2}:\d{2})', first_line)
                            time = time_match.group(1) if time_match else ''
                            
                            # 提取标题和内容
                            if len(lines) > 1:
                                # 第二行通常是标题
                                title = lines[1] if len(lines) > 1 else ''
                                # 剩余是内容
                                content = '\n'.join(lines[2:]) if len(lines) > 2 else ''
                            else:
                                title = text.strip()[:100]
                                content = ''
                            
                            discussions.append({
                                'author': author,
                                'time': time,
                                'title': title[:100] if title else text.strip()[:100],
                                'content': content[:200] if content else '',
                                'raw_text': text.strip()[:300]
                            })
                except:
                    continue
            
            # 去重
            seen = set()
            unique_discussions = []
            for disc in discussions:
                key = disc['title']
                if key not in seen:
                    seen.add(key)
                    unique_discussions.append(disc)
            
            discussions = unique_discussions
            
            print(f'      提取到 {len(discussions)} 条讨论')
                    
        except Exception as e:
            print(f"      提取讨论失败: {e}")
        
        return discussions[:50]
    
    async def _extract_question_bank_items(self, page) -> List[Dict]:
        """提取题库信息"""
        questions = []
        
        try:
            question_rows = await page.query_selector_all('tr[data-id], .question-item, li[data-id]')
            
            for row in question_rows[:50]:
                try:
                    name_elem = await row.query_selector('.question-name, td:nth-child(1), .name')
                    if name_elem:
                        name = await name_elem.inner_text()
                        question_id = await row.get_attribute('data-id')
                        
                        questions.append({
                            'name': name.strip(),
                            'question_id': question_id or ''
                        })
                except:
                    continue
                    
        except Exception as e:
            pass
        
        return questions
    
    async def _extract_generic_items(self, page) -> List[Dict]:
        """通用提取方法"""
        items = []
        
        try:
            # 提取所有列表项
            list_items = await page.query_selector_all('tr[data-id], li[data-id], .item')
            
            for item in list_items[:50]:
                try:
                    text = await item.inner_text()
                    item_id = await item.get_attribute('data-id')
                    
                    if text.strip():
                        items.append({
                            'content': text.strip(),
                            'id': item_id or ''
                        })
                except:
                    continue
                    
        except Exception as e:
            pass
        
        return items


def print_menu_info(menu_name: str, menu_info: dict):
    """打印菜单信息"""
    if menu_info.get('error'):
        print(f"\n  {menu_name}: {menu_info['error']}")
        return
    
    items = menu_info.get('items', [])
    if not items:
        print(f"\n  {menu_name}: 未获取到数据")
        return
    
    print(f"\n  {menu_name} (共 {menu_info['total']} 项):")
    print("  " + "=" * 80)
    
    for i, item in enumerate(items[:10], 1):  # 只显示前10条
        name = item.get('name', item.get('title', item.get('content', '未知')))
        id_val = item.get('exam_id', item.get('homework_id', item.get('id', '')))
        
        print(f"  {i}. {name[:50]} {f'(ID: {id_val})' if id_val else ''}")
    
    if len(items) > 10:
        print(f"  ... 还有 {len(items) - 10} 项")
    
    print("  " + "=" * 80)


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通课程完整信息获取工具')
    parser.add_argument('course_id', type=str, help='课程ID')
    parser.add_argument('--menus', type=str, nargs='+', default=None,
                        help='要获取的菜单（考试、作业、统计、资料、通知、讨论、题库等）')
    parser.add_argument('--cookie-file', type=str, default=None, help='Cookie文件路径')
    parser.add_argument('--output', type=str, default='table', choices=['table', 'json'],
                        help='输出格式: table(表格) 或 json')
    parser.add_argument('--save', type=str, default=None, help='保存到文件')
    parser.add_argument('--show-browser', action='store_true', help='显示浏览器窗口')
    
    args = parser.parse_args()
    
    # 创建课程信息管理器
    manager = CourseFullInfoManager(cookie_file=args.cookie_file)
    
    # 获取课程信息
    result = await manager.get_course_full_info(
        args.course_id,
        menus=args.menus,
        headless=not args.show_browser
    )
    
    # 输出结果
    if args.output == 'json':
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
    else:
        if result['success']:
            print(f"\n✓ 成功获取课程完整信息")
            print(f"课程ID: {result['course_id']}")
            
            # 打印各个菜单信息
            for menu_name, menu_info in result['menus'].items():
                print_menu_info(menu_name, menu_info)
            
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