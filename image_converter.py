import os
from pathlib import Path
from PIL import Image


SUPPORTED_IMAGE_FORMATS = ['png', 'jpg', 'webp', 'bmp']


def is_image_file(file_path: str) -> bool:
    ext = Path(file_path).suffix.lower().lstrip('.')
    return ext in SUPPORTED_IMAGE_FORMATS or ext == 'jpeg'


def get_available_target_formats(source_ext: str) -> list:
    source_ext = source_ext.lower().lstrip('.')
    if source_ext == 'jpeg':
        source_ext = 'jpg'
    if source_ext not in SUPPORTED_IMAGE_FORMATS:
        return []
    return [f for f in SUPPORTED_IMAGE_FORMATS if f != source_ext]


def convert_image(
    source_path: str,
    target_path: str,
    target_format: str,
    quality: int = 90,
    png_compression: int = 6,
    scale_mode: str = 'none',
    scale_percent: int = 100,
    max_width: int = 1920,
    max_height: int = 1080
) -> tuple[bool, str]:
    try:
        source_path = Path(source_path)
        target_path = Path(target_path)
        
        if not source_path.exists():
            return False, f"源文件不存在: {source_path}"
        
        target_format = target_format.lower().lstrip('.')
        if target_format == 'jpeg':
            target_format = 'jpg'
        
        pil_format = 'JPEG' if target_format == 'jpg' else target_format.upper()
        
        with Image.open(source_path) as img:
            original_width, original_height = img.size
            
            if scale_mode == 'percent':
                new_width = int(original_width * scale_percent / 100)
                new_height = int(original_height * scale_percent / 100)
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            elif scale_mode == 'max_size':
                ratio = min(max_width / original_width, max_height / original_height)
                if ratio < 1:
                    new_width = int(original_width * ratio)
                    new_height = int(original_height * ratio)
                    img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            if img.mode == 'RGBA' and target_format in ['jpg', 'bmp']:
                background = Image.new('RGB', img.size, (255, 255, 255))
                background.paste(img, mask=img.split()[3])
                img = background
            elif img.mode == 'P':
                img = img.convert('RGBA')
            
            save_kwargs = {}
            if target_format == 'jpg':
                save_kwargs['quality'] = quality
                if img.mode == 'RGBA':
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[3])
                    img = background
            elif target_format == 'webp':
                save_kwargs['quality'] = quality
            elif target_format == 'png':
                save_kwargs['compress_level'] = min(max(png_compression, 0), 9)
            
            img.save(target_path, pil_format, **save_kwargs)
        
        return True, "转换成功"
    
    except Exception as e:
        return False, f"转换失败: {str(e)}"


def convert_images_batch(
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
        success, message = convert_image(source_path, target_path, target_format)
        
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
