import os
import json
import csv
from pathlib import Path
from typing import Any


SUPPORTED_TABLE_FORMATS = ['csv', 'xlsx', 'json']


def is_table_file(file_path: str) -> bool:
    ext = Path(file_path).suffix.lower().lstrip('.')
    return ext in SUPPORTED_TABLE_FORMATS


def get_available_target_formats(source_ext: str) -> list:
    source_ext = source_ext.lower().lstrip('.')
    if source_ext not in SUPPORTED_TABLE_FORMATS:
        return []
    return [f for f in SUPPORTED_TABLE_FORMATS if f != source_ext]


def read_csv(file_path: str) -> list[dict]:
    with open(file_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        return list(reader)


def write_csv(file_path: str, data: list[dict]) -> None:
    if not data:
        with open(file_path, 'w', encoding='utf-8-sig', newline='') as f:
            pass
        return
    
    fieldnames = list(data[0].keys())
    with open(file_path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)


def read_json(file_path: str) -> list[dict]:
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    if isinstance(data, dict):
        return [data]
    elif isinstance(data, list):
        return data
    else:
        raise ValueError("JSON 格式不支持，需要是对象或数组")


def write_json(file_path: str, data: list[dict]) -> None:
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def read_xlsx(file_path: str) -> list[dict]:
    import pandas as pd
    df = pd.read_excel(file_path)
    return df.to_dict('records')


def write_xlsx(file_path: str, data: list[dict]) -> None:
    import pandas as pd
    df = pd.DataFrame(data)
    df.to_excel(file_path, index=False, engine='openpyxl')


def convert_table(
    source_path: str,
    target_path: str,
    target_format: str
) -> tuple[bool, str]:
    try:
        source_path = Path(source_path)
        target_path = Path(target_path)
        
        if not source_path.exists():
            return False, f"源文件不存在: {source_path}"
        
        source_ext = source_path.suffix.lower().lstrip('.')
        target_format = target_format.lower().lstrip('.')
        
        if source_ext == 'csv':
            data = read_csv(str(source_path))
        elif source_ext == 'json':
            data = read_json(str(source_path))
        elif source_ext == 'xlsx':
            data = read_xlsx(str(source_path))
        else:
            return False, f"不支持的源文件格式: {source_ext}"
        
        if target_format == 'csv':
            write_csv(str(target_path), data)
        elif target_format == 'json':
            write_json(str(target_path), data)
        elif target_format == 'xlsx':
            write_xlsx(str(target_path), data)
        else:
            return False, f"不支持的目标格式: {target_format}"
        
        return True, "转换成功"
    
    except Exception as e:
        return False, f"转换失败: {str(e)}"


def convert_tables_batch(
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
        success, message = convert_table(source_path, target_path, target_format)
        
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
