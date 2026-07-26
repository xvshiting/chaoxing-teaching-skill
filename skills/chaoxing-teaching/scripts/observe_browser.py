#!/usr/bin/env python3
"""
学习通页面浏览器观察工具
打开浏览器并截图，帮助分析页面结构
"""

import asyncio
import json
from pathlib import Path
from playwright.async_api import async_playwright

async def observe_pages():
    # 加载cookie
    cookie_file = Path.home() / '.chaoxing' / 'cookies.json'
    with open(cookie_file, 'r') as f:
        cookies = json.load(f)
    
    async with async_playwright() as p:
        # 启动非headless模式（显示浏览器）
        print('启动浏览器...')
        browser = await p.chromium.launch(headless=False, slow_mo=1000)
        context = await browser.new_context(viewport={'width': 1920, 'height': 1080})
        
        await context.add_cookies([
            {'name': c['name'], 'value': c['value'], 'domain': c.get('domain', '.chaoxing.com'), 'path': c.get('path', '/')}
            for c in cookies
        ])
        
        page = await context.new_page()
        
        # 1. 访问课程列表
        print('\n步骤1: 访问课程列表...')
        await page.goto('https://mooc1-1.chaoxing.com/mooc-ans/visit/courselistdata', wait_until='networkidle', timeout=30000)
        await page.wait_for_timeout(2000)
        await page.screenshot(path='/tmp/step1_course_list.png')
        
        # 2. 点击线性代数课程
        print('步骤2: 点击线性代数课程...')
        course_link = await page.query_selector('a[href*="coursecontroller/isNewCourse"][href*="236123335"]')
        await course_link.click()
        
        # 等待新页面
        await page.wait_for_timeout(5000)
        
        # 获取当前页面
        pages = context.pages
        course_page = pages[-1]  # 最新页面
        await course_page.wait_for_load_state('networkidle', timeout=30000)
        await course_page.screenshot(path='/tmp/step2_course_page.png')
        
        print(f'课程页面URL: {course_page.url}')
        
        # 3. 点击管理菜单
        print('\n步骤3: 点击管理菜单...')
        manage_menu = await course_page.query_selector('a[title="管理"]')
        await manage_menu.click()
        await course_page.wait_for_timeout(5000)
        await course_page.screenshot(path='/tmp/step3_after_manage.png')
        
        # 4. 访问管理iframe
        print('步骤4: 查找管理iframe...')
        iframe_elem = await course_page.query_selector('iframe[id*="frame_content"]')
        iframe_src = await iframe_elem.get_attribute('src')
        print(f'管理iframe URL: {iframe_src}')
        
        # 在新标签页打开iframe
        if iframe_src.startswith('/'):
            iframe_src = f'https://mooc2-ans.chaoxing.com{iframe_src}'
        
        manage_page = await context.new_page()
        await manage_page.goto(iframe_src, wait_until='networkidle', timeout=30000)
        await manage_page.wait_for_timeout(3000)
        await manage_page.screenshot(path='/tmp/step4_manage_page.png')
        
        # 获取管理页面HTML
        manage_html = await manage_page.content()
        with open('/tmp/manage_page.html', 'w', encoding='utf-8') as f:
            f.write(manage_html)
        print('管理页面HTML已保存: /tmp/manage_page.html')
        
        # 查找班级列表
        print('\n步骤5: 查找班级列表...')
        
        # 查找li元素
        li_elements = await manage_page.query_selector_all('li')
        print(f'找到 {len(li_elements)} 个li元素')
        
        # 查找班级相关元素
        class_divs = await manage_page.query_selector_all('div')
        print(f'找到 {len(class_divs)} 个div元素')
        
        # 尝试点击班级
        # 查找包含"软工"文本的元素
        soft_eng_elem = await manage_page.query_selector('text="软工"')
        if soft_eng_elem:
            print('找到包含"软工"的元素')
            
            # 获取其父元素
            parent = await soft_eng_elem.evaluate_handle('el => el.closest("li, div")')
            parent_elem = parent.as_element()
            
            if parent_elem:
                # 高亮元素
                await parent_elem.evaluate('el => el.style.border = "3px solid red"')
                await manage_page.screenshot(path='/tmp/step5_class_found.png')
                
                # 点击班级
                print('点击班级...')
                await parent_elem.click()
                await manage_page.wait_for_timeout(3000)
                await manage_page.screenshot(path='/tmp/step6_after_click_class.png')
                
                # 查找学生按钮
                print('\n步骤6: 查找学生按钮...')
                student_btns = await manage_page.query_selector_all('button:has-text("学生"), a:has-text("学生"), button:has-text("成员")')
                print(f'找到 {len(student_btns)} 个学生/成员按钮')
                
                if student_btns:
                    # 点击第一个
                    btn_text = await student_btns[0].inner_text()
                    print(f'点击按钮: {btn_text}')
                    await student_btns[0].click()
                    await manage_page.wait_for_timeout(3000)
                    await manage_page.screenshot(path='/tmp/step7_after_click_student.png')
                    
                    # 获取学生列表HTML
                    student_html = await manage_page.content()
                    with open('/tmp/student_page.html', 'w', encoding='utf-8') as f:
                        f.write(student_html)
                    print('学生页面HTML已保存: /tmp/student_page.html')
        
        print('\n浏览器保持打开，您可以手动操作查看...')
        print('按Ctrl+C关闭浏览器')
        
        # 保持浏览器打开
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            print('\n关闭浏览器...')
        
        await browser.close()

if __name__ == '__main__':
    asyncio.run(observe_pages())