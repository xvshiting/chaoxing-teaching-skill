#!/usr/bin/env python3
"""
学习通课程管理信息获取工具
通过 管理菜单 获取教师团队、成绩权重、课程管理、操作日志等信息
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


class CourseManageInfoManager:
    """课程管理信息管理器"""
    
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
    
    async def get_all_manage_info(self, course_id: str, headless: bool = True) -> dict:
        """
        获取课程管理所有信息
        
        Args:
            course_id: 课程ID
            headless: 是否无头模式
        
        Returns:
            {
                'success': bool,
                'course_id': str,
                'teacher_team': dict,
                'score_weight': dict,
                'course_settings': dict,
                'operation_logs': dict,
                'course_review': dict,
                'error': str or None
            }
        """
        result = {
            'success': False,
            'course_id': course_id,
            'teacher_team': {},
            'score_weight': {},
            'course_settings': {},
            'operation_logs': {},
            'course_review': {},
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        cookies = self.load_cookies()
        if not cookies:
            result['error'] = '未找到登录状态，请先登录'
            return result
        
        print(f"正在获取课程 {course_id} 的管理信息...")
        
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
                
                # 3. 点击管理菜单
                print("  步骤3: 点击管理菜单...")
                manage_menu = await course_page.query_selector('a[title="管理"]')
                
                if not manage_menu:
                    result['error'] = '未找到管理菜单，可能没有教师权限'
                    await browser.close()
                    return result
                
                await manage_menu.click()
                await course_page.wait_for_timeout(5000)
                
                # 4. 获取管理iframe的src
                print("  步骤4: 访问管理页面...")
                iframe_elem = await course_page.query_selector('iframe[id*="frame_content"]')
                
                if not iframe_elem:
                    result['error'] = '未找到管理iframe'
                    await browser.close()
                    return result
                
                iframe_src = await iframe_elem.get_attribute('src')
                
                if iframe_src.startswith('/'):
                    iframe_src = f'https://mooc2-ans.chaoxing.com{iframe_src}'
                
                # 5. 在新页面打开管理页面
                manage_page = await context.new_page()
                await manage_page.goto(iframe_src, wait_until='networkidle', timeout=30000)
                await manage_page.wait_for_timeout(5000)
                
                # 6. 获取各个模块信息
                print("  步骤5: 获取各个模块信息...")
                
                # 教师团队管理
                print("    - 教师团队管理...")
                result['teacher_team'] = await self._get_teacher_team(manage_page)
                await manage_page.wait_for_timeout(1000)
                
                # 成绩权重
                print("    - 成绩权重...")
                result['score_weight'] = await self._get_score_weight(manage_page)
                await manage_page.wait_for_timeout(1000)
                
                # 课程管理
                print("    - 课程管理...")
                result['course_settings'] = await self._get_course_settings(manage_page)
                await manage_page.wait_for_timeout(1000)
                
                # 操作日志
                print("    - 操作日志...")
                result['operation_logs'] = await self._get_operation_logs(manage_page)
                await manage_page.wait_for_timeout(1000)
                
                # 课程评审
                print("    - 课程评审...")
                result['course_review'] = await self._get_course_review(manage_page)
                
                result['success'] = True
                print("  ✓ 成功获取所有管理信息")
                
                await manage_page.close()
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
    
    async def _get_teacher_team(self, page) -> Dict:
        """获取教师团队管理信息"""
        teacher_team = {
            'teachers': [],
            'total': 0,
            'error': None
        }
        
        try:
            # 点击教师团队管理标签
            teacher_tab = await page.query_selector('#teachManageIteam')
            if teacher_tab:
                await teacher_tab.click()
                await page.wait_for_timeout(3000)
                
                # 提取教师信息
                teacher_elems = await page.query_selector_all('ul.dataBody_td[personid]')
                
                for elem in teacher_elems:
                    # 获取教师ID
                    personid = await elem.get_attribute('personid')
                    uid = await elem.get_attribute('uid')
                    teamteachid = await elem.get_attribute('teamteachid')
                    role = await elem.get_attribute('role')
                    
                    # 从操作按钮中提取教师姓名
                    transfer_btn = await elem.query_selector('.transfer_course')
                    if transfer_btn:
                        personname = await transfer_btn.get_attribute('personname')
                    else:
                        personname = '未知'
                    
                    # 提取教师详细信息
                    name_elem = await elem.query_selector('.teacher-name, .name')
                    if not name_elem:
                        # 尝试其他方式获取姓名
                        text_content = await elem.inner_text()
                        # 从文本中提取姓名
                        name_match = re.search(r'[\u4e00-\u9fa5]{2,4}', text_content)
                        if name_match:
                            personname = name_match.group()
                    
                    teacher_team['teachers'].append({
                        'personid': personid,
                        'uid': uid,
                        'teamteachid': teamteachid,
                        'role': role,
                        'name': personname.strip() if personname else '未知'
                    })
                
                teacher_team['total'] = len(teacher_team['teachers'])
                
                # 尝试获取创建者信息
                creater_elem = await page.query_selector('ul.dataBody_td[uid]')
                if creater_elem:
                    creater_uid = await creater_elem.get_attribute('uid')
                    # 通常创建者是第一个教师
                    
        except Exception as e:
            teacher_team['error'] = str(e)
        
        return teacher_team
    
    async def _get_score_weight(self, page) -> Dict:
        """获取成绩权重信息"""
        score_weight = {
            'weights': [],
            'total_percent': 0,
            'limits': {},
            'error': None
        }
        
        try:
            # 点击成绩权重标签
            weight_tab = await page.query_selector('#scoreWeightIteam')
            if weight_tab:
                await weight_tab.click()
                await page.wait_for_timeout(3000)
                
                # 动态发现所有权重输入项
                # 查找所有带 name 属性的 number 类型输入框
                all_inputs = await page.query_selector_all('input[type="number"][name]')
                
                seen_fields = {}  # 用于去重：field_name -> weight_info
                
                for input_elem in all_inputs:
                    try:
                        name = await input_elem.get_attribute('name')
                        value = await input_elem.get_attribute('value')
                        input_id = await input_elem.get_attribute('id')
                        
                        if not name or value is None:
                            continue
                        
                        # 获取class属性，用于判断是否是主权重输入框
                        class_attr = await input_elem.get_attribute('class') or ''
                        is_main_weight = 'num' in class_attr or 'Weight' in (input_id or '')
                        
                        # 判断是权重还是限制条件
                        if 'Limit' in name or 'Rate' in name:
                            # 这是限制条件
                            limit_value = float(value) if value else 0
                            if limit_value > 0:
                                label = await self._get_label_for_input(page, input_elem, name)
                                score_weight['limits'][label] = int(limit_value)
                        elif is_main_weight:
                            # 这是主要权重项
                            percent = float(value) if value else 0
                            
                            # 动态获取项目名称
                            item_name = await self._get_weight_item_name(page, input_elem, name)
                            
                            # 去重：如果同名字段已存在，优先保留有值的
                            if name in seen_fields:
                                if percent > seen_fields[name]['percent']:
                                    seen_fields[name] = {
                                        'name': item_name,
                                        'field': name,
                                        'percent': percent
                                    }
                            else:
                                seen_fields[name] = {
                                    'name': item_name,
                                    'field': name,
                                    'percent': percent
                                }
                    except Exception as e:
                        continue
                
                # 将去重后的结果添加到列表
                score_weight['weights'] = list(seen_fields.values())
                
                # 计算总权重
                score_weight['total_percent'] = sum(w['percent'] for w in score_weight['weights'])
                
                # 按权重排序
                score_weight['weights'].sort(key=lambda x: (x['percent'], x['name']), reverse=True)
                
        except Exception as e:
            score_weight['error'] = str(e)
        
        return score_weight
    
    async def _get_weight_item_name(self, page, input_elem, field_name: str) -> str:
        """动态获取权重项目名称"""
        try:
            # 方法1: 查找前面的 label 元素
            parent = await input_elem.evaluate_handle('el => el.parentElement')
            if parent:
                # 查找同级的 label 或文本元素
                label_elem = await parent.query_selector('label, .item-name, .weight-name')
                if label_elem:
                    text = await label_elem.inner_text()
                    if text and text.strip():
                        return text.strip()
                
                # 查找前面的文本节点
                prev_text = await input_elem.evaluate('''
                    el => {
                        let prev = el.previousElementSibling;
                        while (prev) {
                            if (prev.textContent && prev.textContent.trim()) {
                                return prev.textContent.trim();
                            }
                            prev = prev.previousElementSibling;
                        }
                        // 查找父元素的前面
                        let parent = el.parentElement;
                        if (parent) {
                            let prevParent = parent.previousElementSibling;
                            if (prevParent && prevParent.textContent) {
                                let text = prevParent.textContent.trim();
                                // 提取第一行或前20个字符
                                text = text.split('\\n')[0].substring(0, 20);
                                return text;
                            }
                        }
                        return null;
                    }
                ''')
                
                if prev_text and prev_text.strip():
                    return prev_text.strip()
            
            # 方法2: 根据 name 属性推断中文名称
            name_mapping = {
                'video': '视频',
                'ceyan': '测验',
                'work': '作业',
                'test': '考试',
                'exam': '考试',
                'aiEvaluate': 'AI评价',
                'pbl': 'PBL项目',
                'attend': '签到',
                'active': '互动',
                'bbs': '讨论',
                'visitTime': '访问时长',
                'readTime': '阅读时长',
                'liveTime': '直播',
                'interactiveQuestion': '互动问答',
                'offline': '线下',
                'course': '课程',
                'task': '任务',
                'chapter': '章节'
            }
            
            # 尝试直接匹配
            if field_name in name_mapping:
                return name_mapping[field_name]
            
            # 尝试部分匹配
            for key, value in name_mapping.items():
                if key.lower() in field_name.lower():
                    return value
            
            # 方法3: 使用字段名本身（格式化后）
            # 将驼峰命名转换为可读格式
            readable_name = re.sub(r'([A-Z])', r' \1', field_name).strip()
            return readable_name if readable_name else field_name
            
        except Exception:
            return field_name
    
    async def _get_label_for_input(self, page, input_elem, field_name: str) -> str:
        """获取输入框对应的标签名称"""
        try:
            # 根据 name 属性推断限制条件的名称
            limit_mapping = {
                'activeLimit': '互动次数限制',
                'visitTimeLimit': '访问时长限制(分钟)',
                'readTimeLimit': '阅读时长限制(分钟)',
                'liveTimeLimit': '直播时长限制(分钟)',
                'liveViewingRate': '直播观看比例'
            }
            
            if field_name in limit_mapping:
                return limit_mapping[field_name]
            
            # 通用处理：将字段名转换为可读格式
            readable_name = re.sub(r'([A-Z])', r' \1', field_name).strip()
            return readable_name if readable_name else field_name
            
        except Exception:
            return field_name
    
    async def _get_course_settings(self, page) -> Dict:
        """获取课程管理信息"""
        course_settings = {
            'settings': {},
            'status': '',
            'error': None
        }
        
        try:
            # 点击课程管理标签
            settings_tab = await page.query_selector('#courseSetIteam')
            if settings_tab:
                await settings_tab.click()
                await page.wait_for_timeout(3000)
                
                # 获取页面HTML
                html = await page.content()
                
                # 提取课程状态
                state_match = re.search(r'课程状态[：:]\s*([^\s<]+)', html)
                if state_match:
                    course_settings['status'] = state_match.group(1).strip()
                
                # 提取各种设置信息
                # 课程名称
                name_match = re.search(r'课程名称[：:]\s*([^\s<]+)', html)
                if name_match:
                    course_settings['settings']['course_name'] = name_match.group(1).strip()
                
                # 课程学期
                semester_match = re.search(r'学期[：:]\s*([^\s<]+)', html)
                if semester_match:
                    course_settings['settings']['semester'] = semester_match.group(1).strip()
                
                # 尝试获取hidden input中的配置
                hidden_inputs = await page.query_selector_all('input[type="hidden"][id], input[type="hidden"][name]')
                for input_elem in hidden_inputs:
                    input_id = await input_elem.get_attribute('id')
                    input_name = await input_elem.get_attribute('name')
                    input_value = await input_elem.get_attribute('value')
                    
                    if input_id and input_value:
                        course_settings['settings'][input_id] = input_value
                    elif input_name and input_value:
                        course_settings['settings'][input_name] = input_value
                
        except Exception as e:
            course_settings['error'] = str(e)
        
        return course_settings
    
    async def _get_operation_logs(self, page) -> Dict:
        """获取操作日志信息"""
        operation_logs = {
            'teacher_logs': [],
            'student_drop_logs': [],
            'student_add_logs': [],
            'error': None
        }
        
        try:
            # 点击操作日志标签
            log_tab = await page.query_selector('#courseLogIteam')
            if log_tab:
                await log_tab.click()
                await page.wait_for_timeout(3000)
                
                # 获取教师管理日志
                html = await page.content()
                
                # 尝试从HTML中提取日志信息
                # 操作日志通常是动态加载的，可能需要等待更长时间
                await page.wait_for_timeout(2000)
                
                # 查找所有日志列表项
                log_items = await page.query_selector_all('.dataList li, .log-item')
                
                for item in log_items[:50]:
                    try:
                        text = await item.inner_text()
                        if text and text.strip():
                            # 尝试提取信息
                            operation_logs['teacher_logs'].append({
                                'description': text.strip(),
                                'ip': '',
                                'time': ''
                            })
                    except:
                        pass
                
                # 点击学生退课日志
                drop_tab = await page.query_selector('#logTabs li[data="2"]')
                if drop_tab:
                    await drop_tab.click()
                    await page.wait_for_timeout(2000)
                    
                    log_items = await page.query_selector_all('.dataList li, .log-item')
                    for item in log_items[:50]:
                        try:
                            text = await item.inner_text()
                            if text and text.strip():
                                operation_logs['student_drop_logs'].append({
                                    'student_name': text.strip(),
                                    'time': ''
                                })
                        except:
                            pass
                
                # 点击学生加班日志
                add_tab = await page.query_selector('#logTabs li[data="3"]')
                if add_tab:
                    await add_tab.click()
                    await page.wait_for_timeout(2000)
                    
                    log_items = await page.query_selector_all('.dataList li, .log-item')
                    for item in log_items[:50]:
                        try:
                            text = await item.inner_text()
                            if text and text.strip():
                                operation_logs['student_add_logs'].append({
                                    'student_name': text.strip(),
                                    'time': ''
                                })
                        except:
                            pass
                
        except Exception as e:
            operation_logs['error'] = str(e)
        
        return operation_logs
    
    async def _get_course_review(self, page) -> Dict:
        """获取课程评审信息"""
        course_review = {
            'review_url': '',
            'error': None
        }
        
        try:
            # 课程评审是一个链接
            review_link = await page.query_selector('#reportViewIteam')
            if review_link:
                review_url = await review_link.get_attribute('href')
                course_review['review_url'] = review_url
                
        except Exception as e:
            course_review['error'] = str(e)
        
        return course_review


def print_teacher_team(teacher_team: dict):
    """打印教师团队信息"""
    if not teacher_team.get('teachers'):
        print("  未获取到教师团队信息")
        return
    
    print("\n  教师团队管理:")
    print("  " + "=" * 60)
    for i, teacher in enumerate(teacher_team['teachers'], 1):
        print(f"  {i}. {teacher['name']} (ID: {teacher['personid']}, 角色: {teacher['role']})")
    print("  " + "=" * 60)
    print(f"  共 {teacher_team['total']} 名教师")


def print_score_weight(score_weight: dict):
    """打印成绩权重信息"""
    if not score_weight.get('weights'):
        print("  未获取到成绩权重信息")
        return
    
    print("\n  成绩权重设置:")
    print("  " + "=" * 80)
    
    # 按权重排序显示
    sorted_weights = sorted(score_weight['weights'], key=lambda x: x['percent'], reverse=True)
    
    for weight in sorted_weights:
        percent = weight['percent']
        status = '✓ 已启用' if percent > 0 else '○ 未启用'
        print(f"  {weight['name']:<10} {percent:>5.0f}% {status}")
    
    print("  " + "=" * 80)
    print(f"  权重总和: {score_weight['total_percent']:.0f}%")
    
    # 显示限制条件
    if score_weight.get('limits'):
        print("  \n  特殊限制:")
        for key, value in score_weight['limits'].items():
            print(f"    {key}: {value}")


def print_course_settings(course_settings: dict):
    """打印课程管理信息"""
    if not course_settings.get('settings'):
        print("  未获取到课程管理信息")
        return
    
    print("\n  课程管理设置:")
    print("  " + "=" * 60)
    for key, value in course_settings['settings'].items():
        if value and len(value) < 100:  # 只显示较短的信息
            print(f"  {key}: {value}")
    print("  " + "=" * 60)


def print_operation_logs(operation_logs: dict):
    """打印操作日志信息"""
    print("\n  操作日志:")
    print("  " + "=" * 60)
    
    if operation_logs.get('teacher_logs'):
        print("  教师管理日志 (最近5条):")
        for log in operation_logs['teacher_logs'][:5]:
            print(f"    - {log['description']} | IP: {log['ip']} | 时间: {log['time']}")
    
    if operation_logs.get('student_drop_logs'):
        print("  学生退课日志 (最近5条):")
        for log in operation_logs['student_drop_logs'][:5]:
            print(f"    - {log['student_name']} | 时间: {log['time']}")
    
    if operation_logs.get('student_add_logs'):
        print("  学生加班日志 (最近5条):")
        for log in operation_logs['student_add_logs'][:5]:
            print(f"    - {log['student_name']} | 时间: {log['time']}")
    
    print("  " + "=" * 60)


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通课程管理信息获取工具')
    parser.add_argument('course_id', type=str, help='课程ID')
    parser.add_argument('--cookie-file', type=str, default=None, help='Cookie文件路径')
    parser.add_argument('--output', type=str, default='table', choices=['table', 'json'],
                        help='输出格式: table(表格) 或 json')
    parser.add_argument('--save', type=str, default=None, help='保存到文件')
    parser.add_argument('--show-browser', action='store_true', help='显示浏览器窗口')
    
    args = parser.parse_args()
    
    # 创建管理信息管理器
    manager = CourseManageInfoManager(cookie_file=args.cookie_file)
    
    # 获取管理信息
    result = await manager.get_all_manage_info(
        args.course_id,
        headless=not args.show_browser
    )
    
    # 输出结果
    if args.output == 'json':
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
    else:
        if result['success']:
            print(f"\n✓ 成功获取课程管理信息")
            print(f"课程ID: {result['course_id']}")
            
            # 打印各个模块信息
            print_teacher_team(result['teacher_team'])
            print_score_weight(result['score_weight'])
            print_course_settings(result['course_settings'])
            print_operation_logs(result['operation_logs'])
            
            # 课程评审
            if result['course_review'].get('review_url'):
                print("\n  课程评审:")
                print("  " + "=" * 60)
                print(f"  评审链接: {result['course_review']['review_url']}")
                print("  " + "=" * 60)
            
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