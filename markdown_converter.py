import os
from pathlib import Path


SUPPORTED_MD_FORMATS = ['md', 'markdown']


def is_markdown_file(file_path: str) -> bool:
    ext = Path(file_path).suffix.lower().lstrip('.')
    return ext in SUPPORTED_MD_FORMATS


def get_available_target_formats(source_ext: str) -> list:
    source_ext = source_ext.lower().lstrip('.')
    if source_ext not in SUPPORTED_MD_FORMATS:
        return []
    return ['html']


def convert_markdown_to_html(
    source_path: str,
    target_path: str,
    include_styles: bool = True
) -> tuple[bool, str]:
    try:
        source_path = Path(source_path)
        target_path = Path(target_path)
        
        if not source_path.exists():
            return False, f"源文件不存在: {source_path}"
        
        with open(source_path, 'r', encoding='utf-8') as f:
            markdown_content = f.read()
        
        import markdown
        html_body = markdown.markdown(
            markdown_content,
            extensions=[
                'tables',
                'fenced_code',
                'toc',
                'nl2br',
                'sane_lists'
            ]
        )
        
        if include_styles:
            html_content = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{source_path.stem}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            margin: 0 auto;
            max-width: 800px;
            padding: 20px;
            color: #333;
        }}
        h1, h2, h3, h4, h5, h6 {{
            margin-top: 24px;
            margin-bottom: 16px;
            font-weight: 600;
            line-height: 1.25;
        }}
        h1 {{ font-size: 2em; border-bottom: 1px solid #eaecef; padding-bottom: 0.3em; }}
        h2 {{ font-size: 1.5em; border-bottom: 1px solid #eaecef; padding-bottom: 0.3em; }}
        h3 {{ font-size: 1.25em; }}
        h4 {{ font-size: 1em; }}
        p {{ margin-top: 0; margin-bottom: 16px; }}
        a {{ color: #0366d6; text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
        code {{
            background-color: #f6f8fa;
            border-radius: 3px;
            font-size: 85%;
            margin: 0;
            padding: 0.2em 0.4em;
            font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
        }}
        pre {{
            background-color: #f6f8fa;
            border-radius: 3px;
            font-size: 85%;
            line-height: 1.45;
            overflow: auto;
            padding: 16px;
            margin-bottom: 16px;
        }}
        pre code {{
            background-color: transparent;
            border: 0;
            padding: 0;
        }}
        blockquote {{
            border-left: 4px solid #dfe2e5;
            color: #6a737d;
            margin: 0;
            padding: 0 1em;
            margin-bottom: 16px;
        }}
        table {{
            border-collapse: collapse;
            border-spacing: 0;
            margin-bottom: 16px;
            width: 100%;
        }}
        table th, table td {{
            border: 1px solid #dfe2e5;
            padding: 6px 13px;
        }}
        table tr {{
            background-color: #fff;
            border-top: 1px solid #c6cbd1;
        }}
        table tr:nth-child(2n) {{
            background-color: #f6f8fa;
        }}
        ul, ol {{
            margin-top: 0;
            margin-bottom: 16px;
            padding-left: 2em;
        }}
        li {{
            word-wrap: break-all;
        }}
        img {{
            max-width: 100%;
            box-sizing: content-box;
        }}
        hr {{
            background-color: #e1e4e8;
            border: 0;
            height: 0.25em;
            margin: 24px 0;
            padding: 0;
        }}
    </style>
</head>
<body>
{html_body}
</body>
</html>'''
        else:
            html_content = html_body
        
        with open(target_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return True, "转换成功"
    
    except Exception as e:
        return False, f"转换失败: {str(e)}"


def convert_markdown_batch(
    files: list[tuple[str, str, str]],
    progress_callback=None,
    error_callback=None
) -> dict:
    results = {
        'success': 0,
        'failed': 0,
        'failed_files': []
    }
    
    for source_path, target_path, target_format in files:
        success, message = convert_markdown_to_html(source_path, target_path)
        
        if success:
            results['success'] += 1
        else:
            results['failed'] += 1
            results['failed_files'].append({
                'file': source_path,
                'reason': message
            })
        
        if progress_callback:
            progress_callback(source_path, success, message)
    
    return results
