#!/usr/bin/env python3
"""
学习通课程详细信息获取工具
获取教师课程的详细信息，包括班级、学生列表等
"""

import sys
import json
import re
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from chaoxing_api_utils import create_api_client


class CourseDetailParser:
    """课程详情解析器"""
    
    @staticmethod
    def parse_global_variables(html: str) -> Dict:
        """解析课程页面中的全局变量"""
        gv_match = re.search(r'var gv = \{([^}]+)\}', html, re.DOTALL)
        
        if gv_match:
            gv_content = gv_match.group(1)
            fields = re.findall(r'(\w+)\s*:\s*[\"\']([^\"\']+)[\"\']', gv_content)
            return dict(fields)
        
        return {}
    
    @staticmethod
    def parse_student_list(html: str) -> List[Dict]:
        """解析学生列表"""
        students = []
        
        # 找到学生总数
        student_count_match = re.search(r'该班共有<i>(\d+)</i>学生', html)
        total_count = int(student_count_match.group(1)) if student_count_match else 0
        
        # 找到表格内容
        table_start = html.find('<tbody')
        table_end = html.find('</tbody>')
        
        if table_start != -1 and table_end != -1:
            table_content = html[table_start:table_end]
            rows = table_content.split('<tr')
            
            for i, row in enumerate(rows):
                if 'studentId' in row:
                    # 提取学生ID
                    sid_match = re.search(r'value="(\d+)"', row)
                    if sid_match:
                        student_id = sid_match.group(1)
                        
                        # 提取姓名和学号
                        tds = re.findall(r'<td[^>]*>([^<]+)</td>', row)
                        
                        if len(tds) >= 2:
                            student_name = tds[0].strip()
                            student_no = tds[1].strip()
                            
                            students.append({
                                'student_id': student_id,
                                'student_name': student_name,
                                'student_number': student_no,
                                'sequence': i
                            })
        
        return students


class CourseDetailManager:
    """课程详情管理器"""
    
    def __init__(self, cookie_file: str = None):
        """
        初始化课程详情管理器
        
        Args:
            cookie_file: Cookie文件路径
        """
        self.api = create_api_client(cookie_file)
        self.parser = CourseDetailParser()
    
    def get_course_detail(
        self,
        course_id: str,
        clazz_id: str = None,
        debug_file: str = None,
    ) -> Dict:
        """
        获取课程详细信息
        
        Args:
            course_id: 课程ID
            clazz_id: 班级ID（可选，如未提供会尝试自动获取）
        
        Returns:
            {
                'success': bool,
                'course_info': dict,
                'class_info': dict,
                'students': list,
                'error': str or None
            }
        """
        result = {
            'success': False,
            'course_info': {},
            'class_info': {},
            'students': [],
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        # 1. 先校验参数，避免无效调用触发网络请求。
        if not clazz_id:
            result['error'] = 'INVALID_ARGUMENT: 缺少班级ID，请先用 get_course_classes.py 查询后通过 --clazz-id 指定'
            return result

        # 2. 检查登录状态
        login_status = self.api.check_login()
        if not login_status['logged_in']:
            result['error'] = login_status['error']
            return result
        
        # 3. 管理页必须使用明确的班级 ID。只传递当前调用可验证的参数。
        # cpi/openc 属于账号或课程上下文，
        # 不得硬编码其他用户的值；如平台要求，应从已认证页面动态发现。
        url = '/teachingClassManage/teachingClassList'
        params = {'courseId': course_id, 'classId': clazz_id, 'ut': 't'}
        
        print(f"正在获取课程详情...")
        html = self.api.get_html(url, params=params, base='mooc')
        
        if not html:
            result['error'] = '获取课程页面失败'
            return result
        
        # 调试页面可能包含个人信息，仅在调用者明确指定时保存。
        if debug_file:
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write(html)
            print(f"  调试：已保存HTML到 {debug_file}")
        
        # 4. 解析课程信息
        gv = self.parser.parse_global_variables(html)
        
        result['course_info'] = {
            'course_id': gv.get('courseId', course_id),
            'clazz_id': gv.get('clazzid', clazz_id),
            'user_id': gv.get('userid', ''),
            'school_id': gv.get('schoolid', ''),
        }
        
        # 5. 解析班级信息
        student_count_match = re.search(r'该班共有<i>(\d+)</i>学生', html)
        if student_count_match:
            result['class_info']['student_count'] = int(student_count_match.group(1))
        
        # 提取页面标题作为课程名称
        title_match = re.search(r'<title>([^<]+)-管理</title>', html)
        if title_match:
            result['course_info']['course_name'] = title_match.group(1)
        
        # 6. 解析学生列表
        students = self.parser.parse_student_list(html)
        result['students'] = students
        result['success'] = True
        
        return result
    
    def get_student_list(self, course_id: str, clazz_id: str) -> Dict:
        """
        获取课程学生名单
        
        Args:
            course_id: 课程ID
            clazz_id: 班级ID
        
        Returns:
            {
                'success': bool,
                'students': list,
                'total': int,
                'error': str or None
            }
        """
        detail = self.get_course_detail(course_id, clazz_id)
        
        return {
            'success': detail['success'],
            'students': detail['students'],
            'total': len(detail['students']),
            'error': detail['error'],
            'timestamp': detail['timestamp']
        }


def print_course_detail(course_detail: Dict):
    """打印课程详情"""
    if not course_detail['success']:
        print(f"\n✗ 获取失败: {course_detail['error']}")
        return
    
    print("\n" + "=" * 80)
    print("课程详细信息")
    print("=" * 80)
    
    # 课程信息
    course_info = course_detail['course_info']
    print(f"\n课程名称: {course_info.get('course_name', '未知')}")
    print(f"课程ID: {course_info.get('course_id', 'N/A')}")
    print(f"班级ID: {course_info.get('clazz_id', 'N/A')}")
    print(f"学校ID: {course_info.get('school_id', 'N/A')}")
    
    # 班级信息
    class_info = course_detail['class_info']
    print(f"\n班级学生数: {class_info.get('student_count', 0)}")
    
    # 学生列表
    students = course_detail['students']
    if students:
        print(f"\n学生名单 ({len(students)} 人):")
        print(f"{'序号':<6} {'学生ID':<12} {'姓名':<20} {'学号':<20}")
        print("-" * 80)
        
        for i, student in enumerate(students, 1):
            print(f"{i:<6} {student['student_id']:<12} {student['student_name']:<20} {student['student_number']:<20}")
        
        print("=" * 80)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通课程详情获取工具')
    parser.add_argument('course_id', type=str, help='课程ID')
    parser.add_argument('--clazz-id', type=str, default=None, help='班级ID')
    parser.add_argument('--cookie-file', type=str, default=None, help='Cookie文件路径')
    parser.add_argument('--output', type=str, default='table', choices=['table', 'json'],
                        help='输出格式: table(表格) 或 json')
    parser.add_argument('--save', type=str, default=None, help='保存到文件')
    parser.add_argument('--students-only', action='store_true', help='只显示学生列表')
    parser.add_argument('--debug-file', type=str, default=None,
                        help='明确指定后才保存原始HTML（可能包含个人信息）')
    
    args = parser.parse_args()
    
    # 创建管理器
    manager = CourseDetailManager(cookie_file=args.cookie_file)
    
    # 获取课程详情
    if args.students_only:
        result = manager.get_student_list(args.course_id, args.clazz_id)
    else:
        result = manager.get_course_detail(
            args.course_id,
            args.clazz_id,
            debug_file=args.debug_file,
        )
    
    # 输出结果
    if args.output == 'json':
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
    else:
        if args.students_only:
            # 只显示学生列表
            if result['success']:
                print(f"\n学生列表 ({result['total']} 人):")
                print(f"{'序号':<6} {'学生ID':<12} {'姓名':<20} {'学号':<20}")
                print("-" * 80)
                
                for i, student in enumerate(result['students'], 1):
                    print(f"{i:<6} {student['student_id']:<12} {student['student_name']:<20} {student['student_number']:<20}")
                
                print("=" * 80)
            else:
                print(f"\n✗ 获取失败: {result['error']}")
        else:
            print_course_detail(result)
    
    # 保存到文件
    if args.save:
        with open(args.save, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"\n✓ 已保存到 {args.save}")
    
    # 返回退出码
    sys.exit(0 if result['success'] else 1)


if __name__ == "__main__":
    main()
