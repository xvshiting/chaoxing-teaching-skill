#!/usr/bin/env python3
"""
学习通课程列表获取工具
获取学生或教师的课程列表信息
"""

import sys
import json
import re
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from chaoxing_api_utils import ChaoxingAPI, create_api_client


class CourseListParser:
    """课程列表HTML解析器"""
    
    @staticmethod
    def parse_student_courses(html: str) -> List[Dict]:
        """
        解析学生课程列表页面
        
        Args:
            html: HTML文本
        
        Returns:
            课程列表
        """
        courses = []
        
        # 方法1: 使用正则表达式提取课程信息
        # 匹配模式: href="/visit/stucoursemiddle?courseid=123&clazzid=456..."课程名称</a>
        pattern = r'href="/visit/stucoursemiddle\?courseid=(\d+)[^"]*"[^>]*>([^<]+)</a>'
        matches = re.findall(pattern, html)
        
        for course_id, course_name in matches:
            course_name = course_name.strip()
            if course_name and len(course_name) > 1:  # 过滤空名称
                courses.append({
                    'course_id': course_id,
                    'course_name': course_name,
                    'source': 'regex_pattern1'
                })
        
        # 方法2: 如果方法1没找到，尝试其他模式
        if not courses:
            # 匹配课程卡片
            pattern2 = r'data-coursename="([^"]+)"[^>]*data-courseid="(\d+)"'
            matches2 = re.findall(pattern2, html)
            
            for course_name, course_id in matches2:
                course_name = course_name.strip()
                if course_name:
                    courses.append({
                        'course_id': course_id,
                        'course_name': course_name,
                        'source': 'regex_pattern2'
                    })
        
        # 方法3: 尝试匹配课程封面标题
        if not courses:
            pattern3 = r'<a[^>]*class="[^"]*course[^"]*"[^>]*title="([^"]+)"[^>]*href="[^"]*courseid=(\d+)'
            matches3 = re.findall(pattern3, html, re.IGNORECASE)
            
            for course_name, course_id in matches3:
                course_name = course_name.strip()
                if course_name:
                    courses.append({
                        'course_id': course_id,
                        'course_name': course_name,
                        'source': 'regex_pattern3'
                    })
        
        # 去重
        seen = set()
        unique_courses = []
        for course in courses:
            key = (course['course_id'], course['course_name'])
            if key not in seen:
                seen.add(key)
                unique_courses.append(course)
        
        return unique_courses
    
    @staticmethod
    def extract_user_info(html: str) -> Dict:
        """
        从页面中提取用户信息
        
        Args:
            html: HTML文本
        
        Returns:
            用户信息字典
        """
        user_info = {}
        
        # 提取用户名
        user_match = re.search(r'userName\s*[:=]\s*["\']([^"\']+)["\']', html)
        if user_match:
            user_info['name'] = user_match.group(1)
        
        # 提取用户ID
        uid_match = re.search(r'userId\s*[:=]\s*["\']?(\d+)["\']?', html)
        if uid_match:
            user_info['user_id'] = uid_match.group(1)
        
        return user_info


class CourseManager:
    """课程管理器"""
    
    def __init__(self, cookie_file: str = None):
        """
        初始化课程管理器
        
        Args:
            cookie_file: Cookie文件路径
        """
        self.api = create_api_client(cookie_file)
    
    def get_student_courses(self, start: int = 0) -> Dict:
        """
        获取学生课程列表
        
        Args:
            start: 分页起始位置，默认0
        
        Returns:
            {
                'success': bool,
                'courses': list,
                'total': int,
                'user_info': dict,
                'error': str or None
            }
        """
        result = {
            'success': False,
            'courses': [],
            'total': 0,
            'user_info': {},
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        # 1. 检查登录状态
        login_status = self.api.check_login()
        if not login_status['logged_in']:
            result['error'] = login_status['error']
            return result
        
        result['user_info'] = login_status['user_info'] or {}
        
        # 2. 获取课程列表页面
        print(f"正在获取课程列表 (start={start})...")
        html = self.api.get_html(
            '/visit/interaction',
            params={'start': start},
            base='mooc'
        )
        
        if not html:
            result['error'] = '获取课程页面失败'
            return result
        
        # 3. 解析课程列表
        parser = CourseListParser()
        courses = parser.parse_student_courses(html)
        
        result['courses'] = courses
        result['total'] = len(courses)
        result['success'] = True
        
        # 4. 尝试提取更多用户信息
        extra_user_info = parser.extract_user_info(html)
        if extra_user_info:
            result['user_info'].update(extra_user_info)
        
        return result
    
    def get_teacher_courses(self) -> Dict:
        """
        获取教师课程列表
        
        Returns:
            同get_student_courses
        """
        # 教师课程列表可能在不同的端点
        # 暂时使用学生课程列表页面，后续根据实际情况调整
        return self.get_student_courses()
    
    def get_course_count(self) -> Dict:
        """
        获取课程数量统计
        
        Returns:
            {
                'success': bool,
                'total': int,
                'error': str or None
            }
        """
        result = {
            'success': False,
            'total': 0,
            'error': None
        }
        
        courses_result = self.get_student_courses()
        if courses_result['success']:
            result['success'] = True
            result['total'] = courses_result['total']
        else:
            result['error'] = courses_result['error']
        
        return result


def print_courses_table(courses: List[Dict], title: str = "课程列表"):
    """以表格形式打印课程列表"""
    if not courses:
        print("暂无课程")
        return
    
    print(f"\n{title}")
    print("=" * 60)
    print(f"{'序号':<6} {'课程ID':<12} {'课程名称':<40}")
    print("-" * 60)
    
    for i, course in enumerate(courses, 1):
        course_id = course.get('course_id', 'N/A')
        course_name = course.get('course_name', '未知')
        # 截断过长的课程名
        if len(course_name) > 38:
            course_name = course_name[:35] + "..."
        print(f"{i:<6} {course_id:<12} {course_name:<40}")
    
    print("=" * 60)
    print(f"共 {len(courses)} 门课程\n")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通课程列表获取工具')
    parser.add_argument('--cookie-file', type=str, default=None, help='Cookie文件路径')
    parser.add_argument('--start', type=int, default=0, help='分页起始位置')
    parser.add_argument('--output', type=str, default='table', choices=['table', 'json'],
                        help='输出格式: table(表格) 或 json')
    parser.add_argument('--save', type=str, default=None, help='保存到文件')
    
    args = parser.parse_args()
    
    # 创建课程管理器
    manager = CourseManager(cookie_file=args.cookie_file)
    
    # 获取课程列表
    result = manager.get_student_courses(start=args.start)
    
    # 输出结果
    if args.output == 'json':
        # JSON格式输出
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
    else:
        # 表格格式输出
        if result['success']:
            print(f"\n✓ 成功获取课程列表")
            if result['user_info']:
                print(f"  用户: {result['user_info'].get('name', '未知')}")
                print(f"  学校: {result['user_info'].get('school', '未知')}")
            
            print_courses_table(result['courses'])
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
    main()
