#!/usr/bin/env python3
"""
学习通教师课程列表获取工具
获取教师教授的所有课程信息，包括班级、学生数等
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


class TeacherCourseParser:
    """教师课程列表HTML解析器"""
    
    @staticmethod
    def parse_teacher_courses(html: str) -> List[Dict]:
        """
        解析教师课程列表页面
        
        教师课程列表包含：
        - 课程ID、班级ID
        - 课程名称
        - 教师姓名
        
        Args:
            html: HTML文本
        
        Returns:
            课程列表
        """
        courses = []
        
        # 方法1: 匹配课程卡片（实际发现的格式）
        # <li class="course clearfix" courseId="..." clazzId="..."
        pattern1 = r'<li class="course clearfix" courseId="(\d+)" clazzId="(\d+)".*?<span class="course-name overHidden2" title="([^"]+)">.*?<p class="line2" title="([^"]+)"'
        matches1 = re.findall(pattern1, html, re.DOTALL)
        
        if matches1:
            for course_id, clazz_id, course_name, teacher_name in matches1:
                courses.append({
                    'course_id': course_id.strip(),
                    'clazz_id': clazz_id.strip(),
                    'course_name': course_name.strip(),
                    'teacher_name': teacher_name.strip(),
                    'role': 'teacher',
                    'source': 'actual_format'
                })
        
        # 方法2: 备用匹配模式
        if not courses:
            pattern2 = r'<li[^>]*courseId["\s:=]+(\d+).*?clazzId["\s:=]+(\d+).*?course-name[^>]*title["\s:=]+["\']([^"\']+)["\']'
            matches2 = re.findall(pattern2, html, re.DOTALL | re.IGNORECASE)
            
            for course_id, clazz_id, course_name in matches2:
                courses.append({
                    'course_id': course_id.strip(),
                    'clazz_id': clazz_id.strip(),
                    'course_name': course_name.strip(),
                    'role': 'teacher',
                    'source': 'pattern2'
                })
        
        # 去重
        seen = set()
        unique_courses = []
        for course in courses:
            key = (course.get('course_id', ''), course.get('course_name', ''))
            if key not in seen:
                seen.add(key)
                unique_courses.append(course)
        
        return unique_courses
    
    @staticmethod
    def extract_course_details(html: str) -> List[Dict]:
        """
        提取课程详细信息（学生数、班级数等）
        
        Args:
            html: HTML文本
        
        Returns:
            详细课程信息列表
        """
        details = []
        
        # 提取学生人数
        student_count_pattern = r'学生[数人数]*[：:]\s*(\d+)'
        student_counts = re.findall(student_count_pattern, html)
        
        # 提取班级数
        class_count_pattern = r'班级[数]*[：:]\s*(\d+)'
        class_counts = re.findall(class_count_pattern, html)
        
        # 提取课程状态
        status_pattern = r'(进行中|已结束|未开始|待开课)'
        statuses = re.findall(status_pattern, html)
        
        # 组合信息（简化处理，实际需要更复杂的逻辑）
        if student_counts or class_counts or statuses:
            details.append({
                'student_count': student_counts[0] if student_counts else None,
                'class_count': class_counts[0] if class_counts else None,
                'status': statuses[0] if statuses else None
            })
        
        return details
    
    @staticmethod
    def extract_teacher_info(html: str) -> Dict:
        """
        从页面中提取教师信息
        
        Args:
            html: HTML文本
        
        Returns:
            教师信息字典
        """
        teacher_info = {}
        
        # 提取教师姓名
        teacher_match = re.search(r'teacherName["\s:=]+["\']([^"\']+)["\']', html, re.IGNORECASE)
        if teacher_match:
            teacher_info['teacher_name'] = teacher_match.group(1)
        
        # 提取教师ID
        teacher_id_match = re.search(r'teacherId["\s:=]+["\']?(\d+)["\']?', html, re.IGNORECASE)
        if teacher_id_match:
            teacher_info['teacher_id'] = teacher_id_match.group(1)
        
        # 提取学校
        school_match = re.search(r'school["\s:=]+["\']([^"\']+)["\']', html, re.IGNORECASE)
        if school_match:
            teacher_info['school'] = school_match.group(1)
        
        return teacher_info


class TeacherCourseManager:
    """教师课程管理器"""
    
    # 教师端可能的API端点
    TEACHER_ENDPOINTS = {
        'course_list': '/mooc-ans/visit/courselistdata',  # 实际课程列表API
        'interaction': '/visit/interaction',              # 课程页面
        'my_courses': '/teacher/mycourses',               # 教师课程（推测）
        'course_manage': '/teacher/coursemanage',         # 课程管理（推测）
    }
    
    def __init__(self, cookie_file: str = None):
        """
        初始化教师课程管理器
        
        Args:
            cookie_file: Cookie文件路径
        """
        self.api = create_api_client(cookie_file)
        self.parser = TeacherCourseParser()
    
    def get_teacher_courses(self, endpoint_key: str = 'course_list') -> Dict:
        """
        获取教师课程列表
        
        Args:
            endpoint_key: API端点key，默认 'course_list'
        
        Returns:
            {
                'success': bool,
                'courses': list,
                'total': int,
                'teacher_info': dict,
                'endpoint_used': str,
                'error': str or None
            }
        """
        result = {
            'success': False,
            'courses': [],
            'total': 0,
            'teacher_info': {},
            'endpoint_used': endpoint_key,
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        # 1. 检查登录状态
        login_status = self.api.check_login()
        if not login_status['logged_in']:
            result['error'] = login_status['error']
            return result
        
        result['teacher_info'] = login_status['user_info'] or {}
        
        # 2. 获取课程列表页面
        endpoint = self.TEACHER_ENDPOINTS.get(endpoint_key, self.TEACHER_ENDPOINTS['course_list'])
        
        print(f"正在获取教师课程列表 (端点: {endpoint})...")
        html = self.api.get_html(endpoint, base='mooc')
        
        if not html:
            # 尝试其他端点
            print(f"端点 {endpoint} 失败，尝试其他端点...")
            for key, url in self.TEACHER_ENDPOINTS.items():
                if key != endpoint_key:
                    print(f"  尝试: {url}")
                    html = self.api.get_html(url, base='mooc')
                    if html and 'passport' not in html:
                        result['endpoint_used'] = key
                        break
        
        if not html:
            result['error'] = '获取课程页面失败'
            return result
        
        # 3. 解析课程列表
        courses = self.parser.parse_teacher_courses(html)
        
        result['courses'] = courses
        result['total'] = len(courses)
        result['success'] = True
        
        # 4. 尝试提取更多教师信息
        extra_info = self.parser.extract_teacher_info(html)
        if extra_info:
            result['teacher_info'].update(extra_info)
        
        return result
    
    def get_course_with_classes(self) -> Dict:
        """
        获取课程及班级信息
        
        Returns:
            包含班级信息的课程列表
        """
        result = self.get_teacher_courses()
        
        if result['success'] and result['courses']:
            # 尝试为每个课程获取班级信息
            # 这可能需要额外的API调用
            for course in result['courses']:
                if 'clazz_id' not in course:
                    # 尝试从课程详情获取班级信息
                    # 暂时留空，后续扩展
                    course['classes'] = []
        
        return result
    
    def get_teaching_statistics(self) -> Dict:
        """
        获取教学统计信息
        
        Returns:
            统计数据（总课程数、总学生数等）
        """
        result = {
            'success': False,
            'total_courses': 0,
            'total_students': 0,
            'active_courses': 0,
            'finished_courses': 0,
            'error': None
        }
        
        courses_result = self.get_teacher_courses()
        
        if courses_result['success']:
            result['success'] = True
            result['total_courses'] = courses_result['total']
            
            # 统计学生数（如果有）
            for course in courses_result['courses']:
                student_count = course.get('student_count')
                if student_count:
                    result['total_students'] += int(student_count)
            
            # 统计课程状态
            for course in courses_result['courses']:
                status = course.get('status', '')
                if '进行中' in status or 'active' in status.lower():
                    result['active_courses'] += 1
                elif '已结束' in status or 'finished' in status.lower():
                    result['finished_courses'] += 1
        
        return result


def print_teacher_courses_table(courses: List[Dict], title: str = "教师课程列表"):
    """以表格形式打印教师课程列表"""
    if not courses:
        print("暂无课程")
        return
    
    print(f"\n{title}")
    print("=" * 80)
    print(f"{'序号':<6} {'课程ID':<12} {'班级ID':<12} {'课程名称':<40}")
    print("-" * 80)
    
    for i, course in enumerate(courses, 1):
        course_id = course.get('course_id', 'N/A')
        clazz_id = course.get('clazz_id', '-')
        course_name = course.get('course_name', '未知')
        
        # 截断过长的课程名
        if len(course_name) > 38:
            course_name = course_name[:35] + "..."
        
        print(f"{i:<6} {course_id:<12} {clazz_id:<12} {course_name:<40}")
    
    print("=" * 80)
    print(f"共 {len(courses)} 门课程\n")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通教师课程列表获取工具')
    parser.add_argument('--cookie-file', type=str, default=None, help='Cookie文件路径')
    parser.add_argument('--endpoint', type=str, default='course_list',
                        choices=['course_list', 'my_courses', 'course_manage', 'teaching_list'],
                        help='API端点选择')
    parser.add_argument('--output', type=str, default='table', choices=['table', 'json'],
                        help='输出格式: table(表格) 或 json')
    parser.add_argument('--save', type=str, default=None, help='保存到文件')
    parser.add_argument('--stats', action='store_true', help='显示教学统计信息')
    
    args = parser.parse_args()
    
    # 创建教师课程管理器
    manager = TeacherCourseManager(cookie_file=args.cookie_file)
    
    # 获取课程列表
    result = manager.get_teacher_courses(endpoint_key=args.endpoint)
    
    # 输出结果
    if args.output == 'json':
        # JSON格式输出
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
    else:
        # 表格格式输出
        if result['success']:
            print(f"\n✓ 成功获取教师课程列表")
            if result['teacher_info']:
                teacher_name = result['teacher_info'].get('name', result['teacher_info'].get('teacher_name', '未知'))
                school = result['teacher_info'].get('school', '未知')
                print(f"  教师: {teacher_name}")
                print(f"  学校: {school}")
            
            print_teacher_courses_table(result['courses'])
            
            # 显示统计信息
            if args.stats:
                stats = manager.get_teaching_statistics()
                if stats['success']:
                    print("\n教学统计:")
                    print(f"  总课程数: {stats['total_courses']}")
                    print(f"  进行中课程: {stats['active_courses']}")
                    print(f"  已结束课程: {stats['finished_courses']}")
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
