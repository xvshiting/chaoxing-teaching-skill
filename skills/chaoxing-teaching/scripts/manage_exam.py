#!/usr/bin/env python3
"""
学习通考试管理脚本

功能：
1. 查看考试列表和详情
2. 查看未交卷学生名单
3. 延长考试时间（保留接口，当前禁用）
4. 查看学生成绩
5. 批阅考试

作者: Auto-generated
日期: 2025-01-07
"""

import asyncio
import argparse
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
try:
    from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout
except ImportError:
    async_playwright = None
    PlaywrightTimeout = TimeoutError


class ExamManager:
    """考试管理器"""
    
    def __init__(self):
        self.cookie_file = Path.home() / '.chaoxing' / 'cookies.json'
        
    def load_cookies(self) -> Optional[List[Dict]]:
        """加载cookies"""
        if not self.cookie_file.exists():
            return None
        
        with open(self.cookie_file, 'r') as f:
            return json.load(f)
    
    async def get_exam_list(self, course_id: str, clazz_id: str = None, headless: bool = True) -> Dict:
        """
        获取考试列表
        
        Args:
            course_id: 课程ID
            clazz_id: 班级ID（可选）
            headless: 是否无头模式
        
        Returns:
            {
                'success': bool,
                'exams': [
                    {
                        'exam_id': str,
                        'title': str,
                        'time_range': str,
                        'status': str,
                        'statistics': dict
                    }
                ],
                'error': str or None
            }
        """
        result = {
            'success': False,
            'course_id': course_id,
            'exams': [],
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        cookies = self.load_cookies()
        if not cookies:
            result['error'] = '未找到登录状态，请先登录'
            return result
        
        print(f"正在获取课程 {course_id} 的考试列表...")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=headless)
            context = await browser.new_context(viewport={'width': 1920, 'height': 1080})
            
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
                # 访问课程列表
                print("  步骤1: 访问课程列表...")
                await page.goto(
                    'https://mooc1-1.chaoxing.com/mooc-ans/visit/courselistdata',
                    wait_until='networkidle',
                    timeout=30000
                )
                await page.wait_for_timeout(2000)
                
                # 点击课程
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
                
                # 获取课程页面
                pages = context.pages
                course_page = pages[-1]
                await course_page.wait_for_load_state('networkidle', timeout=30000)
                
                # 点击考试菜单
                print("  步骤3: 点击考试菜单...")
                exam_menu = await course_page.query_selector('a[title="考试"]')
                
                if not exam_menu:
                    result['error'] = '未找到考试菜单'
                    await browser.close()
                    return result
                
                await exam_menu.click()
                await course_page.wait_for_timeout(5000)
                
                # 获取考试iframe
                print("  步骤4: 获取考试列表...")
                iframe = await course_page.query_selector('iframe[id*="frame_content"]')
                
                if not iframe:
                    result['error'] = '未找到考试iframe'
                    await browser.close()
                    return result
                
                iframe_src = await iframe.get_attribute('src')
                
                if iframe_src.startswith('/'):
                    iframe_src = f'https://mooc2-ans.chaoxing.com{iframe_src}'
                
                # 在新页面打开
                exam_page = await context.new_page()
                await exam_page.goto(iframe_src, wait_until='networkidle', timeout=30000)
                await exam_page.wait_for_timeout(5000)
                
                # 提取考试列表
                title_elems = await exam_page.query_selector_all('h2.list_li_tit, .jobTit')
                
                for title_elem in title_elems:
                    try:
                        title = await title_elem.inner_text()
                        title = title.strip()
                        
                        if not title:
                            continue
                        
                        # 获取父容器
                        parent = await title_elem.evaluate_handle('el => el.closest(".list_li_content") || el.closest("li")')
                        parent_elem = parent.as_element()
                        
                        if parent_elem:
                            # 提取考试ID
                            exam_id = await parent_elem.get_attribute('data')
                            
                            # 提取时间
                            time_elem = await parent_elem.query_selector('.jobTime, .list_li_time')
                            time_range = await time_elem.inner_text() if time_elem else ''
                            
                            # 提取状态
                            status_elem = await parent_elem.query_selector('.jobSta, .list_li_sta')
                            status = await status_elem.inner_text() if status_elem else ''
                            
                            result['exams'].append({
                                'exam_id': exam_id or '',
                                'title': title,
                                'time_range': time_range.strip(),
                                'status': status.strip()
                            })
                    except:
                        continue
                
                result['success'] = True
                print(f"  ✓ 找到 {len(result['exams'])} 个考试")
                
                await exam_page.close()
                await course_page.close()
                await browser.close()
                
            except PlaywrightTimeout:
                result['error'] = '页面加载超时'
                print("  ✗ 页面加载超时")
                await browser.close()
            except Exception as e:
                result['error'] = f'获取失败: {e}'
                print(f"  ✗ 错误: {e}")
                await browser.close()
        
        return result
    
    async def get_unsubmitted_students(
        self,
        course_id: str,
        exam_id: str,
        clazz_id: str = None,
        headless: bool = True
    ) -> Dict:
        """
        获取未交卷学生名单
        
        Args:
            course_id: 课程ID
            exam_id: 考试ID
            clazz_id: 班级ID（可选）
            headless: 是否无头模式
        
        Returns:
            {
                'success': bool,
                'exam_id': str,
                'exam_title': str,
                'total_students': int,
                'submitted_count': int,
                'unsubmitted_count': int,
                'unsubmitted_students': [
                    {
                        'name': str,
                        'student_no': str,
                        'student_id': str
                    }
                ],
                'error': str or None
            }
        """
        result = {
            'success': False,
            'course_id': course_id,
            'exam_id': exam_id,
            'exam_title': '',
            'total_students': 0,
            'submitted_count': 0,
            'unsubmitted_count': 0,
            'unsubmitted_students': [],
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        cookies = self.load_cookies()
        if not cookies:
            result['error'] = '未找到登录状态，请先登录'
            return result
        
        print(f"正在获取考试 {exam_id} 的未交卷学生...")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=headless)
            context = await browser.new_context(viewport={'width': 1920, 'height': 1080})
            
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
                # 访问批阅页面
                print("  步骤1: 访问批阅页面...")
                
                # 需要从考试页面获取正确的批阅URL
                # 先访问考试列表页面
                exam_list_url = f'https://mooc2-ans.chaoxing.com/mooc2-ans/exam/test?courseid={course_id}&clazzid=-1&courseId={course_id}&classId=-1&clazzId=-1'
                
                await page.goto(exam_list_url, wait_until='networkidle', timeout=30000)
                await page.wait_for_timeout(5000)
                
                # 查找目标考试并点击进入批阅页面
                exam_elem = await page.query_selector(f'.list_li_content[data="{exam_id}"]')
                
                if not exam_elem:
                    # 尝试查找包含考试标题的元素
                    title_elems = await page.query_selector_all('h2.list_li_tit')
                    for title_elem in title_elems:
                        title = await title_elem.inner_text()
                        if title.strip():
                            parent = await title_elem.evaluate_handle('el => el.closest(".list_li_content")')
                            parent_elem = parent.as_element()
                            if parent_elem:
                                data_id = await parent_elem.get_attribute('data')
                                if data_id == exam_id:
                                    exam_elem = parent_elem
                                    break
                
                if exam_elem:
                    # 查找批阅按钮
                    mark_btn = await exam_elem.query_selector('a:has-text("批阅"), button:has-text("批阅")')
                    
                    if mark_btn:
                        await mark_btn.click()
                        await page.wait_for_timeout(5000)
                        
                        # 获取新打开的批阅页面
                        pages = context.pages
                        mark_page = pages[-1]
                        
                        await mark_page.wait_for_load_state('networkidle', timeout=30000)
                        await mark_page.wait_for_timeout(8000)
                        
                        # 在批阅页面上操作
                        page = mark_page
                    else:
                        result['error'] = '未找到批阅按钮'
                        await browser.close()
                        return result
                else:
                    result['error'] = f'未找到考试 {exam_id}'
                    await browser.close()
                    return result
                
                # 查找考试标题
                print("  步骤2: 获取考试信息...")
                title_elem = await page.query_selector('.paperTitle, h1, .exam-title')
                if title_elem:
                    result['exam_title'] = await title_elem.inner_text()
                    result['exam_title'] = result['exam_title'].strip()
                
                # 查找统计信息
                print("  步骤3: 获取统计信息...")
                
                # 查找包含统计信息的元素
                stat_elems = await page.query_selector_all('div, p, span')
                
                for elem in stat_elems:
                    try:
                        text = await elem.inner_text()
                        
                        # 查找包含统计信息的文本
                        if '全部' in text and '已交' in text and '未交' in text:
                            # 提取总人数
                            total_match = re.search(r'全部(\d+)名', text)
                            if total_match:
                                result['total_students'] = int(total_match.group(1))
                            
                            # 提取已交卷人数
                            submitted_match = re.search(r'已交(\d+)', text)
                            if submitted_match:
                                result['submitted_count'] = int(submitted_match.group(1))
                            
                            # 提取未交卷人数
                            unsubmitted_match = re.search(r'未交(\d+)', text)
                            if unsubmitted_match:
                                result['unsubmitted_count'] = int(unsubmitted_match.group(1))
                            
                            # 找到后就退出
                            if result['total_students'] > 0:
                                break
                    except:
                        continue
                
                # 点击"未交"标签
                print("  步骤4: 点击未交标签...")
                hand_in_div = await page.query_selector('.Hand_in')
                
                if hand_in_div:
                    spans = await hand_in_div.query_selector_all('span')
                    
                    unsubmitted_span = None
                    for span in spans:
                        text = await span.inner_text()
                        if '未交' in text:
                            unsubmitted_span = span
                            break
                    
                    if unsubmitted_span:
                        await unsubmitted_span.click()
                        await page.wait_for_timeout(5000)
                        
                        # 提取未交卷学生
                        print("  步骤5: 提取未交卷学生信息...")
                        rows = await page.query_selector_all('tr')
                        
                        seen = set()
                        
                        for row in rows:
                            try:
                                text = await row.inner_text()
                                
                                if '253' in text or re.search(r'\d{9,}', text):
                                    # 提取姓名
                                    name_match = re.search(r'[\u4e00-\u9fa5]{2,4}', text)
                                    # 提取学号
                                    student_no_match = re.search(r'253\d+', text) or re.search(r'\d{9,}', text)
                                    
                                    if name_match and student_no_match:
                                        name = name_match.group()
                                        student_no = student_no_match.group()
                                        
                                        # 过滤掉表头
                                        if name not in ['姓名', '学生', '状态', '批阅', '操作', '返回', '发布']:
                                            key = f'{name}-{student_no}'
                                            
                                            if key not in seen:
                                                seen.add(key)
                                                result['unsubmitted_students'].append({
                                                    'name': name,
                                                    'student_no': student_no,
                                                    'student_id': ''
                                                })
                            except:
                                continue
                
                result['success'] = True
                print(f"  ✓ 找到 {len(result['unsubmitted_students'])} 名未交卷学生")
                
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
    
    async def extend_exam_time(
        self,
        course_id: str,
        exam_id: str,
        student_ids: List[str],
        extend_minutes: int = 30,
        headless: bool = False  # 延长考试时间建议非无头模式
    ) -> Dict:
        """
        延长考试时间（针对特定学生）
        
        Args:
            course_id: 课程ID
            exam_id: 考试ID
            student_ids: 学生ID列表（学号或学生ID）
            extend_minutes: 延长分钟数
            headless: 是否无头模式
        
        Returns:
            {
                'success': bool,
                'exam_id': str,
                'extended_students': [
                    {
                        'student_no': str,
                        'success': bool,
                        'error': str or None
                    }
                ],
                'error': str or None
            }
        """
        # 该操作会修改真实考试状态。旧实现仅导航到管理页便返回成功，
        # 没有提交或回读验证。为避免误报和误操作，在完成可验证实现前禁用。
        result = {
            'success': False,
            'course_id': course_id,
            'exam_id': exam_id,
            'extended_students': [],
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        result['error'] = (
            'NOT_IMPLEMENTED: 延长考试时间属于高风险写操作，当前版本未实现'
            '提交与回读验证，因此已安全禁用'
        )
        return result
    
    async def get_exam_results(
        self,
        course_id: str,
        exam_id: str,
        clazz_id: str = None,
        headless: bool = True
    ) -> Dict:
        """
        获取考试结果（学生成绩）
        
        Args:
            course_id: 课程ID
            exam_id: 考试ID
            clazz_id: 班级ID（可选）
            headless: 是否无头模式
        
        Returns:
            {
                'success': bool,
                'exam_id': str,
                'exam_title': str,
                'results': [
                    {
                        'student_no': str,
                        'name': str,
                        'score': float,
                        'submit_time': str,
                        'status': str
                    }
                ],
                'error': str or None
            }
        """
        result = {
            'success': False,
            'course_id': course_id,
            'exam_id': exam_id,
            'exam_title': '',
            'results': [],
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        cookies = self.load_cookies()
        if not cookies:
            result['error'] = '未找到登录状态，请先登录'
            return result
        
        print(f"正在获取考试 {exam_id} 的成绩...")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=headless)
            context = await browser.new_context(viewport={'width': 1920, 'height': 1080})
            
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
                # 访问批阅页面
                print("  步骤1: 访问批阅页面...")
                mark_url = f'https://mooc2-ans.chaoxing.com/mooc2-ans/exam/test/marklist?clazzid=-1&courseid={course_id}&id={exam_id}'
                
                if clazz_id:
                    mark_url += f'&reviewclassid={clazz_id}'
                
                await page.goto(mark_url, wait_until='networkidle', timeout=30000)
                await page.wait_for_timeout(8000)
                
                # 查找考试标题
                print("  步骤2: 获取考试信息...")
                title_elem = await page.query_selector('.paperTitle, h1, .exam-title')
                if title_elem:
                    result['exam_title'] = await title_elem.inner_text()
                    result['exam_title'] = result['exam_title'].strip()
                
                # 提取学生成绩
                print("  步骤3: 提取学生成绩...")
                
                # 点击"已交"标签
                hand_in_div = await page.query_selector('.Hand_in')
                
                if hand_in_div:
                    spans = await hand_in_div.query_selector_all('span')
                    
                    for span in spans:
                        text = await span.inner_text()
                        if '已交' in text:
                            await span.click()
                            await page.wait_for_timeout(3000)
                            break
                
                # 提取成绩信息
                rows = await page.query_selector_all('tr')
                
                seen = set()
                
                for row in rows:
                    try:
                        text = await row.inner_text()
                        
                        # 查找包含学号的行
                        if '253' in text or re.search(r'\d{9,}', text):
                            # 提取姓名
                            name_match = re.search(r'[\u4e00-\u9fa5]{2,4}', text)
                            # 提取学号
                            student_no_match = re.search(r'253\d+', text) or re.search(r'\d{9,}', text)
                            # 提取成绩
                            score_match = re.search(r'(\d+(?:\.\d+)?)\s*分', text) or re.search(r'(\d+(?:\.\d+)?)', text)
                            
                            if name_match and student_no_match:
                                name = name_match.group()
                                student_no = student_no_match.group()
                                score = float(score_match.group(1)) if score_match else 0.0
                                
                                # 过滤掉表头
                                if name not in ['姓名', '学生', '状态', '批阅', '操作', '返回', '发布']:
                                    key = f'{name}-{student_no}'
                                    
                                    if key not in seen:
                                        seen.add(key)
                                        result['results'].append({
                                            'student_no': student_no,
                                            'name': name,
                                            'score': score,
                                            'submit_time': '',
                                            'status': '已交'
                                        })
                    except:
                        continue
                
                result['success'] = True
                print(f"  ✓ 找到 {len(result['results'])} 条成绩记录")
                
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


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='学习通考试管理工具')
    
    parser.add_argument('course_id', help='课程ID')
    parser.add_argument('--exam-id', help='考试ID')
    parser.add_argument('--clazz-id', help='班级ID')
    parser.add_argument('--action', choices=['list', 'unsubmitted', 'extend', 'results'], 
                       default='list', help='操作类型')
    parser.add_argument('--student-ids', nargs='+', help='学生ID列表（用于延长考试时间）')
    parser.add_argument('--extend-minutes', type=int, default=30, help='延长分钟数')
    parser.add_argument('--output', choices=['json', 'table'], default='table', help='输出格式')
    parser.add_argument('--save', help='保存到文件')
    parser.add_argument('--no-headless', action='store_true', help='非无头模式（显示浏览器）')
    
    args = parser.parse_args()

    if async_playwright is None and args.action != 'extend':
        error = {
            'success': False,
            'error': 'DEPENDENCY_MISSING: 请安装 playwright 和 Chromium',
            'timestamp': datetime.now().isoformat(),
        }
        if args.output == 'json':
            print(json.dumps(error, ensure_ascii=False, indent=2))
        else:
            print(f"错误: {error['error']}")
        raise SystemExit(1)
    
    manager = ExamManager()
    
    if args.action == 'list':
        # 获取考试列表
        result = asyncio.run(manager.get_exam_list(
            args.course_id,
            clazz_id=args.clazz_id,
            headless=not args.no_headless
        ))
        
        if args.output == 'json':
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"\n课程ID: {result['course_id']}")
            print(f"考试数量: {len(result['exams'])}\n")
            
            for i, exam in enumerate(result['exams'], 1):
                print(f"{i}. {exam['title']}")
                print(f"   ID: {exam['exam_id']}")
                print(f"   时间: {exam['time_range']}")
                print(f"   状态: {exam['status']}\n")
        
        if args.save:
            with open(args.save, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"已保存到 {args.save}")
    
    elif args.action == 'unsubmitted':
        # 获取未交卷学生
        if not args.exam_id:
            print("错误: 需要指定 --exam-id")
            raise SystemExit(2)
        
        result = asyncio.run(manager.get_unsubmitted_students(
            args.course_id,
            args.exam_id,
            clazz_id=args.clazz_id,
            headless=not args.no_headless
        ))
        
        if args.output == 'json':
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"\n考试: {result['exam_title']}")
            print(f"总人数: {result['total_students']}")
            print(f"已交卷: {result['submitted_count']}")
            print(f"未交卷: {result['unsubmitted_count']}\n")
            
            if result['unsubmitted_students']:
                print("未交卷学生名单:")
                for i, student in enumerate(result['unsubmitted_students'], 1):
                    print(f"  {i}. {student['name']} ({student['student_no']})")
        
        if args.save:
            with open(args.save, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"\n已保存到 {args.save}")
    
    elif args.action == 'extend':
        # 延长考试时间
        if not args.exam_id:
            print("错误: 需要指定 --exam-id")
            raise SystemExit(2)
        
        if not args.student_ids:
            print("错误: 需要指定 --student-ids")
            raise SystemExit(2)
        
        result = asyncio.run(manager.extend_exam_time(
            args.course_id,
            args.exam_id,
            args.student_ids,
            extend_minutes=args.extend_minutes,
            headless=not args.no_headless
        ))
        
        if args.output == 'json':
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"\n考试ID: {result['exam_id']}")
            print(f"延长分钟数: {args.extend_minutes}")
            print(f"结果: {'成功' if result['success'] else '失败'}")
            
            if result['error']:
                print(f"错误: {result['error']}")
        
        if args.save:
            with open(args.save, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"\n已保存到 {args.save}")
    
    elif args.action == 'results':
        # 获取考试结果
        if not args.exam_id:
            print("错误: 需要指定 --exam-id")
            raise SystemExit(2)
        
        result = asyncio.run(manager.get_exam_results(
            args.course_id,
            args.exam_id,
            clazz_id=args.clazz_id,
            headless=not args.no_headless
        ))
        
        if args.output == 'json':
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"\n考试: {result['exam_title']}")
            print(f"成绩数量: {len(result['results'])}\n")
            
            for i, r in enumerate(result['results'], 1):
                print(f"{i}. {r['name']} ({r['student_no']}): {r['score']}分")
        
        if args.save:
            with open(args.save, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"\n已保存到 {args.save}")

    raise SystemExit(0 if result['success'] else 1)


if __name__ == '__main__':
    main()
