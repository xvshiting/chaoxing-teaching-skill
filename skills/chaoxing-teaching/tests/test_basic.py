#!/usr/bin/env python3
"""
学习通 Skill 测试脚本
测试核心功能是否正常工作
"""

import subprocess
import sys
from pathlib import Path


def run_test(name: str, command: list, expect_success: bool = True) -> bool:
    """
    运行单个测试
    
    Args:
        name: 测试名称
        command: 命令列表
        expect_success: 是否期望成功
    
    Returns:
        测试是否通过
    """
    print(f"\n{'='*60}")
    print(f"测试: {name}")
    print(f"命令: {' '.join(command)}")
    print(f"{'='*60}")
    
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        success = (result.returncode == 0) if expect_success else (result.returncode != 0)
        
        if success:
            print(f"✓ 通过")
            if result.stdout:
                print(f"输出: {result.stdout[:200]}")
        else:
            print(f"✗ 失败")
            print(f"返回码: {result.returncode}")
            if result.stderr:
                print(f"错误: {result.stderr[:200]}")
        
        return success
        
    except subprocess.TimeoutExpired:
        print(f"✗ 超时")
        return False
    except Exception as e:
        print(f"✗ 异常: {e}")
        return False


def main():
    """运行所有测试"""
    print("="*60)
    print("学习通 Skill 功能测试")
    print("="*60)
    
    scripts_dir = Path(__file__).parent.parent / "scripts"
    
    tests = [
        # 测试脚本存在性和帮助信息
        ("帮助信息 - 课程列表", 
         ["python", str(scripts_dir / "get_student_courses.py"), "--help"],
         True),
        
        ("帮助信息 - 班级列表", 
         ["python", str(scripts_dir / "get_course_classes.py"), "--help"],
         True),
        
        ("帮助信息 - 扫码登录", 
         ["python", str(scripts_dir / "chaoxing_qr_login.py"), "--help"],
         True),
        
        # 测试错误处理
        ("错误处理 - 缺少参数", 
         ["python", str(scripts_dir / "get_course_classes.py")],
         False),  # 应该失败（缺少 course_id）
    ]
    
    results = []
    for name, command, expect in tests:
        passed = run_test(name, command, expect)
        results.append((name, passed))
    
    # 汇总结果
    print("\n" + "="*60)
    print("测试汇总")
    print("="*60)
    
    passed_count = sum(1 for _, passed in results if passed)
    total_count = len(results)
    
    for name, passed in results:
        status = "✓" if passed else "✗"
        print(f"{status} {name}")
    
    print(f"\n总计: {passed_count}/{total_count} 通过")
    
    if passed_count == total_count:
        print("\n✓ 所有测试通过！")
        return 0
    else:
        print(f"\n✗ {total_count - passed_count} 个测试失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
