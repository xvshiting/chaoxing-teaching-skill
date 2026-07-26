#!/usr/bin/env python3
"""
学习通API请求工具
提供统一的HTTP请求接口，处理Cookie、Headers、错误等
"""

import json
import time
from pathlib import Path
from typing import Dict, Optional, Any
from urllib.parse import urljoin

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
except ImportError:
    print("请安装 requests: pip install requests")
    raise


class ChaoxingAPI:
    """学习通API请求封装"""
    
    # API基础URL
    BASE_URLS = {
        'passport': 'https://passport2.chaoxing.com',
        'main': 'https://i.chaoxing.com',
        'mooc': 'https://mooc1-1.chaoxing.com',
        'space': 'https://i.mooc.chaoxing.com'
    }
    
    # 请求头模板
    DEFAULT_HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Upgrade-Insecure-Requests': '1',
    }
    
    def __init__(self, cookie_file: str = None):
        """
        初始化API客户端
        
        Args:
            cookie_file: Cookie文件路径，默认 ~/.chaoxing/cookies.json
        """
        if cookie_file is None:
            cookie_file = str(Path.home() / ".chaoxing" / "cookies.json")
        
        self.cookie_file = Path(cookie_file)
        self.session = self._create_session()
        self._load_cookies()
    
    def _create_session(self) -> requests.Session:
        """创建带重试机制的Session"""
        session = requests.Session()
        
        # 设置重试策略
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # 设置默认headers
        session.headers.update(self.DEFAULT_HEADERS)
        
        return session
    
    def _load_cookies(self) -> bool:
        """加载保存的Cookies"""
        if not self.cookie_file.exists():
            return False
        
        try:
            with open(self.cookie_file, 'r', encoding='utf-8') as f:
                cookies = json.load(f)
            
            for cookie in cookies:
                self.session.cookies.set(
                    cookie['name'],
                    cookie['value'],
                    domain=cookie.get('domain'),
                    path=cookie.get('path', '/')
                )
            
            return True
        except Exception as e:
            print(f"加载Cookie失败: {e}")
            return False
    
    def check_login(self) -> Dict[str, Any]:
        """
        检查登录状态
        
        Returns:
            {
                'logged_in': bool,
                'user_info': dict or None,
                'error': str or None
            }
        """
        result = {
            'logged_in': False,
            'user_info': None,
            'error': None
        }
        
        try:
            # 访问课程列表页面（比用户API更可靠）
            resp = self.session.get(
                self.BASE_URLS['mooc'] + '/mooc-ans/visit/courselistdata',
                timeout=10
            )
            
            # 检查是否成功获取数据
            if resp.status_code == 200 and len(resp.text) > 100:
                # 检查是否包含课程信息
                if 'course' in resp.text.lower():
                    result['logged_in'] = True
                    result['user_info'] = {}  # 后续从页面解析
                    return result
            
            # 如果失败，尝试访问主页
            resp = self.session.get(
                self.BASE_URLS['main'] + '/base',
                allow_redirects=False,
                timeout=10
            )
            
            # 检查是否被重定向到登录页
            if resp.status_code in [301, 302]:
                location = resp.headers.get('Location', '')
                if 'passport' in location:
                    result['error'] = '未登录或登录已过期'
                    return result
            
            # 成功访问
            result['logged_in'] = True
            result['user_info'] = {}
            
        except Exception as e:
            result['error'] = f'检查登录状态失败: {e}'
        
        return result
    
    def get(self, url: str, params: Dict = None, base: str = 'mooc', **kwargs) -> requests.Response:
        """
        发送GET请求
        
        Args:
            url: URL路径或完整URL
            params: 查询参数
            base: 基础URL的key ('passport', 'main', 'mooc', 'space')
            **kwargs: 其他requests参数
        
        Returns:
            Response对象
        """
        # 如果不是完整URL，拼接基础URL
        if not url.startswith('http'):
            url = urljoin(self.BASE_URLS.get(base, self.BASE_URLS['mooc']), url)
        
        # 设置Referer
        headers = kwargs.pop('headers', {})
        if 'Referer' not in headers:
            headers['Referer'] = self.BASE_URLS.get(base, self.BASE_URLS['mooc'])
        
        # 添加延迟，避免请求过快
        time.sleep(0.5)
        
        return self.session.get(url, params=params, headers=headers, timeout=15, **kwargs)
    
    def post(self, url: str, data: Dict = None, json_data: Dict = None, base: str = 'mooc', **kwargs) -> requests.Response:
        """
        发送POST请求
        
        Args:
            url: URL路径或完整URL
            data: 表单数据
            json_data: JSON数据
            base: 基础URL的key
            **kwargs: 其他requests参数
        
        Returns:
            Response对象
        """
        if not url.startswith('http'):
            url = urljoin(self.BASE_URLS.get(base, self.BASE_URLS['mooc']), url)
        
        headers = kwargs.pop('headers', {})
        if 'Referer' not in headers:
            headers['Referer'] = self.BASE_URLS.get(base, self.BASE_URLS['mooc'])
        
        time.sleep(0.5)
        
        return self.session.post(url, data=data, json=json_data, headers=headers, timeout=15, **kwargs)
    
    def get_html(self, url: str, params: Dict = None, base: str = 'mooc', **kwargs) -> Optional[str]:
        """
        获取HTML页面内容
        
        Args:
            url: URL路径
            params: 查询参数
            base: 基础URL的key
            **kwargs: 其他参数
        
        Returns:
            HTML文本，失败返回None
        """
        try:
            resp = self.get(url, params=params, base=base, **kwargs)
            
            if resp.status_code == 200:
                # 检查是否被重定向到登录页
                if 'passport' in resp.url:
                    print("登录已过期，请重新登录")
                    return None
                return resp.text
            else:
                print(f"请求失败: HTTP {resp.status_code}")
                return None
                
        except Exception as e:
            print(f"获取页面失败: {e}")
            return None
    
    def get_json(self, url: str, params: Dict = None, base: str = 'mooc', **kwargs) -> Optional[Dict]:
        """
        获取JSON数据
        
        Args:
            url: URL路径
            params: 查询参数
            base: 基础URL的key
            **kwargs: 其他参数
        
        Returns:
            JSON字典，失败返回None
        """
        try:
            resp = self.get(url, params=params, base=base, **kwargs)
            
            if resp.status_code == 200:
                return resp.json()
            else:
                print(f"请求失败: HTTP {resp.status_code}")
                return None
                
        except Exception as e:
            print(f"获取JSON失败: {e}")
            return None


def create_api_client(cookie_file: str = None) -> ChaoxingAPI:
    """
    创建API客户端实例
    
    Args:
        cookie_file: Cookie文件路径
    
    Returns:
        ChaoxingAPI实例
    """
    return ChaoxingAPI(cookie_file=cookie_file)
