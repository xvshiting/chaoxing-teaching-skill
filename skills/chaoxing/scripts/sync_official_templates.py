#!/usr/bin/env python3
"""从学习通真实管理页同步当前官方导入模板到 Skill assets。"""

import argparse
import asyncio
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from manage_authoring import load_cookies, open_course, open_menu


GRAPH_TEMPLATE_URL = (
    "https://mooc1.chaoxing.com/import-export-ans/template/importTopicTemplate.xlsx"
)


def file_record(path: Path, template_id: str, operation: str, source_url: str) -> Dict[str, Any]:
    data = path.read_bytes()
    return {
        "id": template_id,
        "operation": operation,
        "file": path.name,
        "source_url": source_url,
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


async def sync(course_id: str, cookie_file: Path, output_dir: Path) -> Dict[str, Any]:
    from playwright.async_api import async_playwright

    output_dir.mkdir(parents=True, exist_ok=True)
    records: List[Dict[str, Any]] = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(viewport={"width": 1600, "height": 1000})
            await context.add_cookies(load_cookies(cookie_file))
            course = await open_course(context, course_id)

            qbank = await open_menu(course, context, "题库")
            await qbank.wait_for_timeout(1200)
            await qbank.locator("a.insert.mapEdit").click()
            await qbank.locator("li.template-insert").click()
            await qbank.wait_for_timeout(500)
            download_link = qbank.locator('a[onclick="downTemplate()"]')
            if await download_link.count() != 1:
                raise RuntimeError("PARSE_ERROR: 未找到题库 Excel 模板下载入口")
            async with qbank.expect_download(timeout=30000) as download_info:
                await download_link.click()
            download = await download_info.value
            question_path = output_dir / "question-bank-import.xls"
            await download.save_as(question_path)
            records.append(
                file_record(
                    question_path,
                    "question-bank-excel",
                    "question-import",
                    download.url,
                )
            )

            graph_response = await context.request.get(GRAPH_TEMPLATE_URL)
            if not graph_response.ok:
                raise RuntimeError(
                    f"DOWNLOAD_FAILED: 课程图谱模板 HTTP {graph_response.status}"
                )
            graph_path = output_dir / "course-graph-import.xlsx"
            graph_path.write_bytes(await graph_response.body())
            records.append(
                file_record(
                    graph_path,
                    "course-graph-excel",
                    "course-graph-import",
                    GRAPH_TEMPLATE_URL,
                )
            )
        finally:
            await browser.close()

    manifest = {
        "schema_version": 1,
        "provider": "Chaoxing",
        "official": True,
        "discovered_from_course_id": course_id,
        "synced_at": datetime.now().isoformat(),
        "templates": records,
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {"success": True, "output_dir": str(output_dir), **manifest}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course_id")
    parser.add_argument(
        "--cookie-file", default=str(Path.home() / ".chaoxing" / "cookies.json")
    )
    parser.add_argument(
        "--output-dir",
        default=str(Path(__file__).resolve().parent.parent / "assets" / "templates"),
    )
    args = parser.parse_args()
    try:
        output = asyncio.run(
            sync(args.course_id, Path(args.cookie_file), Path(args.output_dir))
        )
    except Exception as exc:
        output = {"success": False, "course_id": args.course_id, "error": str(exc)}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    raise SystemExit(0 if output["success"] else 1)


if __name__ == "__main__":
    main()
