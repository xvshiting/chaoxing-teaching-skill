#!/usr/bin/env python3
"""
学习通扫码登录脚本
使用 Playwright 打开浏览器，显示二维码供用户扫描
"""

import json
import asyncio
import sys
import os
from pathlib import Path
from datetime import datetime

try:
    from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout
except ImportError:
    print("请先安装 playwright: pip install playwright")
    print("然后运行: playwright install chromium")
    sys.exit(1)


class ChaoxingQRLogin:
    """学习通扫码登录类"""
    
    def __init__(self, cookie_file: str = None):
        if cookie_file is None:
            # 默认保存到 ~/.chaoxing/ 目录
            cookie_dir = Path.home() / ".chaoxing"
            cookie_dir.mkdir(parents=True, exist_ok=True)
            cookie_file = str(cookie_dir / "cookies.json")
        self.cookie_file = Path(cookie_file)
        self.login_url = "https://passport2.chaoxing.com/login"
        # 登录成功可能的跳转URL
        self.success_urls = [
            "https://i.chaoxing.com/",
            "https://i.mooc.chaoxing.com/",
            "https://mooc1-1.chaoxing.com/",
        ]
        
    def save_cookies(self, cookies: list):
        """保存cookies到文件"""
        cookie_data = []
        for cookie in cookies:
            cookie_data.append({
                'name': cookie.get('name'),
                'value': cookie.get('value'),
                'domain': cookie.get('domain'),
                'path': cookie.get('path', '/'),
                'expires': cookie.get('expires'),
                'httpOnly': cookie.get('httpOnly', False),
                'secure': cookie.get('secure', False),
            })
        
        with open(self.cookie_file, 'w', encoding='utf-8') as f:
            json.dump(cookie_data, f, indent=2, ensure_ascii=False)
        # Cookie 等同于登录凭据，仅允许当前用户读写。
        os.chmod(self.cookie_file, 0o600)
        
        print(f"\n✓ Cookies已保存到 {self.cookie_file}")
    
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
    
    async def login_with_qr(self, headless: bool = False, timeout: int = 120) -> bool:
        """
        扫码登录
        
        Args:
            headless: 是否无头模式（扫码登录建议设为False，这样可以显示二维码）
            timeout: 等待扫码超时时间（秒）
            
        Returns:
            是否登录成功
        """
        print("=" * 50)
        print("    学习通扫码登录")
        print("=" * 50)
        print(f"\n正在打开浏览器...")
        print(f"请在浏览器中扫描二维码完成登录")
        print(f"等待时间: {timeout} 秒\n")
        
        async with async_playwright() as p:
            # 启动浏览器
            browser = await p.chromium.launch(
                headless=headless,
                args=['--start-maximized'] if not headless else []
            )
            
            context = await browser.new_context(
                viewport=None if not headless else {'width': 1280, 'height': 800},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            
            page = await context.new_page()
            
            try:
                # 打开登录页
                await page.goto(self.login_url, wait_until='networkidle')
                print("✓ 登录页面已加载")
                
                # 等待扫码 - 监听URL变化或登录成功标志
                print("\n📱 请使用学习通APP扫描二维码")
                print("⏳ 等待扫码中...")
                
                start_time = asyncio.get_event_loop().time()
                last_url = page.url
                login_detected = False
                elapsed = 0
                
                while True:
                    current_url = page.url
                    elapsed = asyncio.get_event_loop().time() - start_time
                    
                    # 输出URL变化（调试用）
                    if current_url != last_url:
                        print(f"  → 页面跳转: {current_url}")
                        last_url = current_url
                    
                    # 检查是否登录成功（跳转到主页）
                    for success_url in self.success_urls:
                        if current_url.startswith(success_url):
                            print("\n✓ 检测到页面跳转，登录成功！")
                            login_detected = True
                            break
                        
                    # 也检查是否有登录成功的cookie（有时页面没跳转但cookie已设置）
                    if not login_detected and elapsed > 3:  # 给页面一点时间加载
                        cookies = await context.cookies()
                        # 检查关键cookie
                        has_session = any(c['name'] in ['JSESSIONID', 'uid', 'uf'] and c['domain'] == '.chaoxing.com' 
                                         for c in cookies)
                        if has_session:
                            # 尝试获取用户信息来确认
                            try:
                                result = await page.evaluate('''
                                    async () => {
                                        try {
                                            const resp = await fetch('https://i.chaoxing.com/base/user/getuserinfo');
                                            return await resp.json();
                                        } catch(e) {
                                            return null;
                                        }
                                    }
                                ''')
                                if result and result.get('result'):
                                    print("\n✓ 检测到登录状态！")
                                    login_detected = True
                            except:
                                pass
                    
                    if login_detected:
                        # 获取cookies
                        cookies = await context.cookies()
                        self.save_cookies(cookies)
                        
                        # 获取用户信息
                        await self.get_user_info(page)
                        
                        await browser.close()
                        return True
                    
                    # 检查超时
                    if elapsed > timeout:
                        print(f"\n✗ 等待超时（{timeout}秒）")
                        await browser.close()
                        return False
                    
                    # 显示等待进度
                    remaining = int(timeout - elapsed)
                    if int(elapsed) % 10 == 0 and int(elapsed) > 0 and remaining > 0:
                        print(f"   已等待 {int(elapsed)} 秒，剩余 {remaining} 秒...")
                    
                    await asyncio.sleep(0.5)  # 缩短检查间隔
                    
            except PlaywrightTimeout:
                print("\n✗ 页面加载超时")
                await browser.close()
                return False
            except Exception as e:
                print(f"\n✗ 发生错误: {e}")
                await browser.close()
                return False
    
    async def get_user_info(self, page):
        """获取用户信息"""
        try:
            # 先跳转到 i.chaoxing.com 主页
            print("正在获取用户信息...")
            await page.goto("https://i.chaoxing.com/base", wait_until='load', timeout=15000)
            
            # 访问用户信息接口
            response = await page.evaluate('''
                async () => {
                    const resp = await fetch('https://i.chaoxing.com/base/user/getuserinfo');
                    return await resp.json();
                }
            ''')
            
            if response.get('result'):
                user_info = response.get('msg', {})
                print("\n" + "=" * 40)
                print(" 用户信息")
                print("=" * 40)
                print(f" 姓名: {user_info.get('name', '未知')}")
                print(f" 学号: {user_info.get('studentNo', '未知')}")
                print(f" 学校: {user_info.get('school', '未知')}")
                print(f" 手机: {user_info.get('phone', '未知')}")
                print("=" * 40)
            else:
                print("提示: 无法获取详细用户信息，但登录已成功")
        except Exception as e:
            # 登录成功但获取用户信息失败，不影响主流程
            print(f"提示: 获取用户信息失败 ({e})，但登录已成功")
    
    def verify_cookies_sync(self) -> bool:
        """同步方式验证cookies是否有效（使用requests）"""
        cookies = self.load_cookies()
        if not cookies:
            print("没有保存的cookies")
            return False
        
        print("正在验证保存的登录状态...")
        
        try:
            import requests
            
            # 创建session并加载cookies
            session = requests.Session()
            for cookie in cookies:
                session.cookies.set(
                    cookie['name'],
                    cookie['value'],
                    domain=cookie.get('domain'),
                    path=cookie.get('path', '/')
                )
            
            session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            })
            
            # 尝试访问主页
            response = session.get("https://i.chaoxing.com/base", allow_redirects=False)
            
            # 如果被重定向到登录页，说明未登录
            if response.status_code in [301, 302]:
                location = response.headers.get('Location', '')
                if 'passport' in location:
                    print("✗ 登录已过期")
                    return False
            
            # 检查是否有登录关键cookie
            has_uid = any(c['name'] in ['UID', 'uid', 'uf'] for c in cookies)
            if has_uid:
                # 尝试访问课程列表页面验证
                response = session.get("https://mooc1-1.chaoxing.com/visit/interaction")
                if response.status_code == 200 and 'passport' not in response.url:
                    print(f"✓ 已登录（Cookie验证通过）")
                    return True
            
            print("✗ 登录已过期")
            return False
            
        except Exception as e:
            print(f"验证失败: {e}")
            return False
    
    async def verify_cookies(self) -> bool:
        """验证已保存的cookies是否有效（异步版本，调用同步方法）"""
        return self.verify_cookies_sync()


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='学习通扫码登录工具')
    parser.add_argument('--headless', action='store_true', help='无头模式（不显示浏览器窗口）')
    parser.add_argument('--timeout', type=int, default=120, help='等待扫码超时时间（秒），默认120')
    parser.add_argument('--verify', action='store_true', help='验证已保存的cookies')
    parser.add_argument('--cookie-file', type=str, default=None, help='cookie保存文件路径（默认 ~/.chaoxing/cookies.json）')
    
    args = parser.parse_args()
    
    login = ChaoxingQRLogin(cookie_file=args.cookie_file)
    
    if args.verify:
        # 验证模式
        success = await login.verify_cookies()
        sys.exit(0 if success else 1)
    else:
        # 登录模式
        # 先检查是否有有效的cookies
        if login.cookie_file.exists():
            print("发现保存的登录状态，正在验证...")
            if await login.verify_cookies():
                print("\n已有有效登录状态，如需重新登录请删除cookie文件")
                sys.exit(0)
            print()
        
        # 执行扫码登录
        success = await login.login_with_qr(
            headless=args.headless,
            timeout=args.timeout
        )
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())
