#!/usr/bin/env python3
"""
学习通课程班级列表获取工具
获取某门课程的所有班级信息，包括班级名称、学生人数等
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

from chaoxing_api_utils import create_api_client


class CourseClassesManager:
    """课程班级管理器"""
    
    def __init__(self, cookie_file: str = None):
        """
        初始化课程班级管理器
        
        Args:
            cookie_file: Cookie文件路径
        """
        self.api = create_api_client(cookie_file)
        self.fid = None  # 学校ID，需要从登录信息中获取
    
    def _get_fid(self) -> str:
        """获取学校ID"""
        if self.fid:
            return self.fid
        
        # 从课程列表页面尝试提取fid
        try:
            resp = self.api.session.get(
                self.api.BASE_URLS['mooc'] + '/mooc-ans/visit/courselistdata',
                timeout=10
            )
            
            if resp.status_code == 200:
                # 尝试从HTML中提取fid
                fid_match = re.search(r'fid["\'\s:=]+["\']?(\d+)', resp.text)
                if fid_match:
                    self.fid = fid_match.group(1)
                    return self.fid
        except:
            pass
        
        # 默认值
        return '2126'
    
    def get_course_classes(self, course_id: str) -> Dict:
        """
        获取课程的所有班级列表
        
        Args:
            course_id: 课程ID
        
        Returns:
            {
                'success': bool,
                'course_id': str,
                'classes': list,
                'total_classes': int,
                'total_students': int,
                'active_classes': int,
                'finished_classes': int,
                'is_xueyin_course': bool,
                'error': str or None
            }
        """
        result = {
            'success': False,
            'course_id': course_id,
            'classes': [],
            'total_classes': 0,
            'total_students': 0,
            'active_classes': 0,
            'finished_classes': 0,
            'is_xueyin_course': False,
            'error': None,
            'timestamp': datetime.now().isoformat()
        }
        
        # 1. 检查登录状态
        login_status = self.api.check_login()
        if not login_status['logged_in']:
            result['error'] = login_status['error']
            return result
        
        # 2. 获取学校ID
        fid = self._get_fid()
        
        # 3. 调用班级列表API
        print(f"正在获取课程 {course_id} 的班级列表...")
        
        try:
            url = 'https://mobilelearn.chaoxing.com/v2/apis/class/getClassList'
            
            data = {
                'fid': fid,
                'courseId': course_id,
                'isHaveAuth': 1,
                'ifGetIsXueyin': 1,  # 关键参数：如果是学银课就获取所有班级
                'isNewList': 1
            }
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'https://mobilelearn.chaoxing.com/page/class/classList',
                'Accept': 'application/json',
                'Content-Type': 'application/x-www-form-urlencoded',
            }
            
            resp = self.api.session.post(url, data=data, headers=headers, timeout=15)
            
            if resp.status_code == 200:
                api_result = resp.json()
                
                if api_result.get('result') == 1:
                    result['success'] = True
                    result['is_xueyin_course'] = api_result.get('data', {}).get('isXueyinCourse', False)
                    
                    # 解析班级列表
                    class_array = api_result.get('data', {}).get('classArray', [])
                    
                    for clazz in class_array:
                        class_info = {
                            'class_id': str(clazz.get('id')),
                            'class_name': clazz.get('name', '未知'),
                            'student_count': clazz.get('studentcount', 0),
                            'state': '进行中' if clazz.get('state') == 0 else '已结课',
                            'state_code': clazz.get('state', 0),
                            'semester_id': clazz.get('semesterid'),
                            'course_id': str(clazz.get('courseid')),
                            'is_filed': clazz.get('isfiled', 0)
                        }
                        
                        result['classes'].append(class_info)
                        result['total_students'] += class_info['student_count']
                        
                        if class_info['state_code'] == 0:
                            result['active_classes'] += 1
                        else:
                            result['finished_classes'] += 1
                    
                    result['total_classes'] = len(class_array)
                    
                else:
                    result['error'] = api_result.get('msg', 'API返回失败')
            else:
                result['error'] = f'HTTP {resp.status_code}'
                
        except Exception as e:
            result['error'] = f'获取班级列表失败: {e}'
        
        return result
    
    def get_class_summary(self, course_id: str) -> Dict:
        """
        获取课程班级统计摘要
        
        Args:
            course_id: 课程ID
        
        Returns:
            统计摘要
        """
        classes_result = self.get_course_classes(course_id)
        
        if not classes_result['success']:
            return classes_result
        
        # 按状态分组
        active_classes = [c for c in classes_result['classes'] if c['state_code'] == 0]
        finished_classes = [c for c in classes_result['classes'] if c['state_code'] == 1]
        
        summary = {
            'success': True,
            'course_id': course_id,
            'summary': {
                'total_classes': classes_result['total_classes'],
                'total_students': classes_result['total_students'],
                'active_classes': len(active_classes),
                'finished_classes': len(finished_classes),
                'average_students': round(classes_result['total_students'] / classes_result['total_classes'], 1) if classes_result['total_classes'] > 0 else 0,
                'is_xueyin_course': classes_result['is_xueyin_course']
            },
            'active_classes': active_classes,
            'finished_classes': finished_classes,
            'error': None,
            'timestamp': classes_result['timestamp']
        }
        
        return summary


def print_classes_table(classes: List[Dict], title: str = "班级列表"):
    """以表格形式打印班级列表"""
    if not classes:
        print("暂无班级")
        return
    
    print(f"\n{title}")
    print("=" * 100)
    print(f"{'序号':<6} {'班级名称':<25} {'班级ID':<15} {'学生人数':<10} {'状态':<10}")
    print("-" * 100)
    
    for i, clazz in enumerate(classes, 1):
        class_name = clazz['class_name']
        if len(class_name) > 23:
            class_name = class_name[:20] + "..."
        
        print(f"{i:<6} {class_name:<25} {clazz['class_id']:<15} {clazz['student_count']:<10} {clazz['state']:<10}")
    
    print("=" * 100)


def print_summary(summary: Dict):
    """打印统计摘要"""
    if not summary['success']:
        print(f"\n✗ 获取失败: {summary['error']}")
        return
    
    print("\n" + "=" * 80)
    print("课程班级统计")
    print("=" * 80)
    
    stats = summary['summary']
    
    print(f"\n总班级数: {stats['total_classes']} 个")
    print(f"总学生数: {stats['total_students']} 人")
    print(f"进行中班级: {stats['active_classes']} 个")
    print(f"已结课班级: {stats['finished_classes']} 个")
    print(f"平均每班人数: {stats['average_students']} 人")
    
    if stats['is_xueyin_course']:
        print(f"课程类型: 学银课程")
    else:
        print(f"课程类型: 普通课程")
    
    # 显示班级详情
    if summary['active_classes']:
        print_classes_table(summary['active_classes'], "\n进行中的班级")
    
    if summary['finished_classes']:
        print_classes_table(summary['finished_classes'], "\n已结课的班级")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通课程班级列表获取工具')
    parser.add_argument('course_id', type=str, help='课程ID')
    parser.add_argument('--cookie-file', type=str, default=None, help='Cookie文件路径')
    parser.add_argument('--output', type=str, default='table', choices=['table', 'json'],
                        help='输出格式: table(表格) 或 json')
    parser.add_argument('--save', type=str, default=None, help='保存到文件')
    parser.add_argument('--summary', action='store_true', help='显示统计摘要')
    
    args = parser.parse_args()
    
    # 创建班级管理器
    manager = CourseClassesManager(cookie_file=args.cookie_file)
    
    # 获取班级信息
    if args.summary:
        result = manager.get_class_summary(args.course_id)
    else:
        result = manager.get_course_classes(args.course_id)
    
    # 输出结果
    if args.output == 'json':
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
    else:
        if result['success']:
            print(f"\n✓ 成功获取课程班级列表")
            print(f"课程ID: {result['course_id']}")
            
            if args.summary:
                print_summary(result)
            else:
                print(f"\n总班级数: {result['total_classes']} 个")
                print(f"总学生数: {result['total_students']} 人")
                print(f"进行中: {result['active_classes']} 个, 已结课: {result['finished_classes']} 个")
                
                print_classes_table(result['classes'])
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