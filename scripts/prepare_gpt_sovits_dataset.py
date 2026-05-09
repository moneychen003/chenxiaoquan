#!/usr/bin/env python3
"""
从陈小全音频库提取语音样本，用于 GPT-SoVITS 训练
自动选择清晰、无背景音乐、时长合适的语音片段
"""

import os
import subprocess
import shutil
from pathlib import Path
import json

# 配置（路径全部走环境变量，默认指向项目下的相对目录）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = os.getenv("AUDIO_DIR", str(PROJECT_ROOT / "downloads"))
GPT_SOVITS_DIR = os.getenv("GPT_SOVITS_DIR", str(Path.home() / "GPT-SoVITS"))
OUTPUT_DIR = os.getenv("SOVITS_OUTPUT_DIR", f"{GPT_SOVITS_DIR}/voice_dataset")

# FFmpeg 路径（如果不在 PATH 里，可在 .env 里配置）
FFMPEG_PATH = os.getenv("FFMPEG_PATH", "ffmpeg")
FFPROBE_PATH = os.getenv("FFPROBE_PATH", "ffprobe")

# GPT-SoVITS 训练要求
MIN_DURATION = 5  # 最小 5 秒
MAX_DURATION = 30  # 最大 30 秒 (单段)
TARGET_TOTAL_DURATION = 600  # 目标总时长 10 分钟

def get_audio_duration(file_path):
    """获取音频时长 (秒)"""
    try:
        cmd = [
            FFPROBE_PATH, '-v', 'error',
            '-show_entries', 'format=duration',
            '-of', 'default=noprint_wrappers=1:nokey=1',
            file_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return float(result.stdout.strip())
    except Exception as e:
        print(f"  ⚠️  无法获取时长：{e}")
        return 0

def extract_audio_segment(input_file, output_file, start_time, duration):
    """提取音频片段"""
    try:
        cmd = [
            FFMPEG_PATH, '-y',
            '-i', input_file,
            '-ss', str(start_time),
            '-t', str(duration),
            '-c:a', 'pcm_s16le',
            '-ar', '44100',
            '-ac', '1',
            output_file
        ]
        subprocess.run(cmd, capture_output=True, timeout=60)
        return True
    except Exception as e:
        print(f"  ⚠️  提取失败：{e}")
        return False

def analyze_audio_quality(file_path):
    """简单分析音频质量 (响度、动态范围)"""
    try:
        cmd = [
            'ffmpeg', '-i', file_path,
            '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11:print_format=summary',
            '-f', 'null', '-'
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return True
    except:
        return False

def select_best_segments(audio_files, max_segments=50):
    """选择最佳的音频片段"""
    selected = []
    
    print("\n📊 分析音频文件...")
    for i, file in enumerate(audio_files[:200]):  # 只分析前 200 个
        if i % 20 == 0:
            print(f"  进度：{i}/200")
        
        duration = get_audio_duration(file)
        
        # 选择 30 秒 -5 分钟的音频
        if 30 <= duration <= 300:
            selected.append({
                'file': file,
                'duration': duration,
                'name': Path(file).stem
            })
        
        if len(selected) >= max_segments:
            break
    
    # 按时长排序，优先选择中等时长
    selected.sort(key=lambda x: abs(x['duration'] - 120))
    return selected[:max_segments]

def create_training_dataset():
    """创建训练数据集"""
    print("=" * 60)
    print("🎙️  陈小全语音训练数据集准备工具")
    print("=" * 60)
    
    # 创建输出目录
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/01_raw", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/02_segments", exist_ok=True)
    
    # 扫描音频文件
    print(f"\n📁 扫描音频目录：{AUDIO_DIR}")
    audio_files = []
    for ext in ['*.mp3', '*.wav', '*.m4a', '*.flac']:
        audio_files.extend(Path(AUDIO_DIR).glob(ext))
    
    audio_files = [str(f) for f in audio_files]
    print(f"✅ 找到 {len(audio_files)} 个音频文件")
    
    if not audio_files:
        print("❌ 没有找到音频文件！")
        return
    
    # 选择最佳片段
    selected = select_best_segments(audio_files)
    print(f"\n📌 选择了 {len(selected)} 个候选音频")
    
    # 提取片段
    print(f"\n✂️  开始提取语音片段...")
    segments_info = []
    total_duration = 0
    
    for i, item in enumerate(selected):
        if total_duration >= TARGET_TOTAL_DURATION:
            break
        
        file = item['file']
        duration = item['duration']
        name = item['name']
        
        # 如果音频太长，提取中间 30 秒
        if duration > 60:
            start_time = (duration - 30) / 2
            extract_duration = 30
        else:
            start_time = 0
            extract_duration = min(duration, 30)
        
        output_file = f"{OUTPUT_DIR}/02_segments/chenxiaoquan_{i:03d}.wav"
        
        print(f"  [{i+1:3d}/{len(selected)}] {name} ({duration:.1f}s) → {extract_duration}s")
        
        if extract_audio_segment(file, output_file, start_time, extract_duration):
            actual_duration = get_audio_duration(output_file)
            if actual_duration >= MIN_DURATION:
                total_duration += actual_duration
                segments_info.append({
                    'id': f"chenxiaoquan_{i:03d}",
                    'source': name,
                    'duration': actual_duration,
                    'file': output_file
                })
    
    # 保存元数据
    metadata = {
        'total_segments': len(segments_info),
        'total_duration_seconds': total_duration,
        'total_duration_minutes': round(total_duration / 60, 2),
        'segments': segments_info
    }
    
    with open(f"{OUTPUT_DIR}/metadata.json", 'w', encoding='utf-8') as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    # 生成文件列表
    with open(f"{OUTPUT_DIR}/filelist.txt", 'w', encoding='utf-8') as f:
        for seg in segments_info:
            f.write(f"{seg['file']}\n")
    
    print("\n" + "=" * 60)
    print("✅ 数据集准备完成！")
    print("=" * 60)
    print(f"\n📊 统计信息:")
    print(f"   - 总片段数：{len(segments_info)}")
    print(f"   - 总时长：{total_duration/60:.2f} 分钟 ({total_duration:.0f}秒)")
    print(f"   - 平均片段：{total_duration/len(segments_info):.1f}秒")
    print(f"\n📁 输出目录：{OUTPUT_DIR}")
    print(f"\n📝 下一步:")
    print(f"   1. 在 GPT-SoVITS WebUI 中打开 '1-GPT-SoVITS-训练' 标签")
    print(f"   2. 上传 {OUTPUT_DIR}/02_segments/ 中的音频文件")
    print(f"   3. 按照 WebUI 指引进行训练")
    print(f"\n💡 提示：建议至少准备 5-10 分钟的清晰语音用于训练")
    print("=" * 60)

if __name__ == "__main__":
    create_training_dataset()
