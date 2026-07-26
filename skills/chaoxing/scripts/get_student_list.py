#!/usr/bin/env python3
"""
学习通学生名单获取工具
通过 管理菜单 -> 班级管理 获取班级学生名单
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


class StudentListManager:
    """学生名单管理器"""
    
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
    
    async def get_student_list(self, course_id: str, clazz_id: str = None, headless: bool = True, page_size: int = 100) -> dict:
        """
        获取班级学生名单
        
        Args:
            course_id: 课程ID
            clazz_id: 班级ID（可选，如果不指定则获取第一个班级）
            headless: 是否无头模式
            page_size: 每页显示数量（默认100，避免分页问题）
        
        Returns:
            {
                'success': bool,
                'course_id': str,
                'clazz_id': str,
                'clazz_name': str,
                'students': list,
                'total': int,
                'error': str or None
            }
        """
        result = {
            'success': False,
            'course_id': course_id,
            'clazz_id': clazz_id or '',
            'clazz_name': '',
            'students': [],
            'total': 0,
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        cookies = self.load_cookies()
        if not cookies:
            result['error'] = '未找到登录状态，请先登录'
            return result
        
        print(f"正在获取课程 {course_id} 的学生名单...")
        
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
                
                # 6. 选择班级（如果指定了班级ID）
                if clazz_id:
                    print(f"  步骤5: 选择班级 {clazz_id}...")
                    class_elem = await manage_page.query_selector(f'li[clazz-id="{clazz_id}"]')
                    
                    if class_elem:
                        await class_elem.click()
                        await manage_page.wait_for_timeout(3000)
                        
                        # 获取班级名称
                        clazz_name_elem = await class_elem.query_selector('.clazzName')
                        if clazz_name_elem:
                            result['clazz_name'] = await clazz_name_elem.inner_text()
                            result['clazz_name'] = result['clazz_name'].strip()
                else:
                    # 获取当前选中的班级信息
                    print("  步骤5: 获取当前班级信息...")
                    active_class = await manage_page.query_selector('li.list.active')
                    
                    if active_class:
                        clazz_id_elem = await active_class.get_attribute('clazz-id')
                        if clazz_id_elem:
                            result['clazz_id'] = clazz_id_elem
                        
                        clazz_name_elem = await active_class.query_selector('.clazzName')
                        if clazz_name_elem:
                            result['clazz_name'] = await clazz_name_elem.inner_text()
                            result['clazz_name'] = result['clazz_name'].strip()
                
                # 7. 修改每页显示数量并处理分页
                print(f"  步骤6: 设置每页显示 {page_size} 条...")
                await self._set_page_size(manage_page, page_size)
                await manage_page.wait_for_timeout(3000)
                
                # 8. 提取学生列表数据（支持多页）
                print("  步骤7: 提取学生列表...")
                all_students = await self._extract_all_students(manage_page)
                
                if all_students:
                    result['students'] = all_students
                    result['total'] = len(all_students)
                    result['success'] = True
                    print(f"  ✓ 成功获取 {len(all_students)} 名学生")
                else:
                    result['error'] = '未找到学生数据'
                    print("  ✗ 未找到学生数据")
                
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
    
    async def _set_page_size(self, page, page_size: int):
        """设置每页显示数量"""
        try:
            # 点击每页显示下拉框
            select_box = await page.query_selector('.pageShowNum .select-box')
            if select_box:
                await select_box.click()
                await page.wait_for_timeout(500)
                
                # 点击对应的选项
                option = await page.query_selector(f'.pageShowNum dd:has-text("{page_size}")')
                if option:
                    await option.click()
                    await page.wait_for_timeout(2000)
                    print(f"    已设置每页显示 {page_size} 条")
                else:
                    print(f"    未找到 {page_size} 选项，使用默认设置")
        except Exception as e:
            print(f"    设置每页显示数量失败: {e}")
    
    async def _extract_all_students(self, page) -> List[Dict]:
        """提取所有页的学生信息"""
        all_students = []
        current_page = 1
        
        while True:
            print(f"    正在提取第 {current_page} 页...")
            
            # 提取当前页学生
            students = await self._extract_students(page)
            if students:
                all_students.extend(students)
                print(f"    第 {current_page} 页: {len(students)} 名学生")
            
            # 检查是否有下一页
            next_btn = await page.query_selector('li.xl-nextPage:not(.xl-disabled)')
            if next_btn:
                # 点击下一页
                await next_btn.click()
                await page.wait_for_timeout(3000)
                current_page += 1
            else:
                break
        
        return all_students
    
    async def _extract_students(self, page) -> List[Dict]:
        """
        从页面提取学生信息
        
        Args:
            page: Playwright页面对象
        
        Returns:
            学生列表 [{'name': str, 'student_number': str, 'student_id': str, ...}, ...]
        """
        students = []
        
        try:
            # 方法1: 解析表格行数据
            rows = await page.query_selector_all('tr[data-index]')
            
            for row in rows:
                try:
                    # 获取学生ID（隐藏列）
                    student_id_elem = await row.query_selector('td[data-field="personid"] .layui-table-cell')
                    student_id = await student_id_elem.inner_text() if student_id_elem else ''
                    student_id = student_id.strip()
                    
                    # 获取学生姓名
                    name_elem = await row.query_selector('span.photo-txt')
                    name = await name_elem.inner_text() if name_elem else ''
                    name = name.strip()
                    
                    # 获取学号
                    student_number_elem = await row.query_selector('td[data-field="studentNumber"] .stu-txt')
                    student_number = await student_number_elem.inner_text() if student_number_elem else ''
                    student_number = student_number.strip()
                    
                    # 获取院系
                    group1_elem = await row.query_selector('td[data-field="group1"] .layui-table-cell')
                    department = await group1_elem.inner_text() if group1_elem else ''
                    department = department.strip()
                    
                    # 获取专业
                    group2_elem = await row.query_selector('td[data-field="group2"] .layui-table-cell')
                    major = await group2_elem.inner_text() if group2_elem else ''
                    major = major.strip()
                    
                    # 获取班级
                    group3_elem = await row.query_selector('td[data-field="group3"] .layui-table-cell')
                    class_name = await group3_elem.inner_text() if group3_elem else ''
                    class_name = class_name.strip()
                    
                    # 获取加入时间
                    create_time_elem = await row.query_selector('td[data-field="createTime"] .layui-table-cell')
                    create_time = await create_time_elem.inner_text() if create_time_elem else ''
                    create_time = create_time.strip()
                    
                    if student_id and name:
                        students.append({
                            'student_id': student_id,
                            'name': name,
                            'student_number': student_number,
                            'department': department,
                            'major': major,
                            'class_name': class_name,
                            'join_time': create_time
                        })
                        
                except Exception as e:
                    continue
            
            # 如果方法1失败，尝试方法2：从HTML解析
            if not students:
                students = await self._extract_students_from_html(page)
        
        except Exception as e:
            print(f"    解析学生列表出错: {e}")
        
        return students
    
    async def _extract_students_from_html(self, page) -> List[Dict]:
        """
        从HTML中提取学生信息（备用方法）
        
        Args:
            page: Playwright页面对象
        
        Returns:
            学生列表
        """
        students = []
        
        try:
            # 获取页面HTML
            html = await page.content()
            
            # 使用正则表达式提取学生ID
            student_ids = re.findall(r'removeStudent\((\d+)', html)
            student_ids = list(set(student_ids))  # 去重
            
            # 提取学生姓名
            names = re.findall(r'<span class="photo-txt">([^<]+)</span>', html)
            
            # 提取学号
            student_numbers = re.findall(r'<div class="stu-txt">\s*([^\s<]+)', html)
            
            # 组合数据
            for i, student_id in enumerate(student_ids):
                if student_id == '0':  # 跳过无效ID
                    continue
                
                name = names[i] if i < len(names) else ''
                student_number = student_numbers[i] if i < len(student_numbers) else ''
                
                students.append({
                    'student_id': student_id,
                    'name': name.strip(),
                    'student_number': student_number.strip(),
                    'department': '',
                    'major': '',
                    'class_name': '',
                    'join_time': ''
                })
        
        except Exception as e:
            print(f"    HTML解析出错: {e}")
        
        return students


def print_students_table(students: list, title: str = "学生名单"):
    """以表格形式打印学生名单"""
    if not students:
        print("暂无学生")
        return
    
    print(f"\n{title}")
    print("=" * 100)
    print(f"{'序号':<6} {'姓名':<10} {'学号':<15} {'院系':<20} {'专业':<15}")
    print("-" * 100)
    
    for i, student in enumerate(students, 1):
        name = student.get('name', '未知')[:8]
        student_no = student.get('student_number', '未知')[:13]
        department = student.get('department', '')[:18]
        major = student.get('major', '')[:13]
        
        print(f"{i:<6} {name:<10} {student_no:<15} {department:<20} {major:<15}")
    
    print("=" * 100)
    print(f"共 {len(students)} 名学生\n")


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通学生名单获取工具')
    parser.add_argument('course_id', type=str, help='课程ID')
    parser.add_argument('--clazz-id', type=str, default=None, help='班级ID（可选）')
    parser.add_argument('--cookie-file', type=str, default=None, help='Cookie文件路径')
    parser.add_argument('--output', type=str, default='table', choices=['table', 'json'],
                        help='输出格式: table(表格) 或 json')
    parser.add_argument('--save', type=str, default=None, help='保存到文件')
    parser.add_argument('--show-browser', action='store_true', help='显示浏览器窗口')
    
    args = parser.parse_args()
    
    # 创建学生名单管理器
    manager = StudentListManager(cookie_file=args.cookie_file)
    
    # 获取学生名单
    result = await manager.get_student_list(
        args.course_id,
        clazz_id=args.clazz_id,
        headless=not args.show_browser
    )
    
    # 输出结果
    if args.output == 'json':
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
    else:
        if result['success']:
            print(f"\n✓ 成功获取学生名单")
            print(f"课程ID: {result['course_id']}")
            print(f"班级ID: {result['clazz_id']}")
            if result['clazz_name']:
                print(f"班级名称: {result['clazz_name']}")
            
            print_students_table(result['students'], f"\n学生名单 (共 {result['total']} 人)")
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
