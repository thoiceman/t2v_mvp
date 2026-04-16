import os
import requests
import tempfile
import logging
from typing import List
try:
    from moviepy.editor import VideoFileClip, concatenate_videoclips
except ImportError:
    from moviepy import VideoFileClip, concatenate_videoclips

logger = logging.getLogger("t2v_mvp")

def stitch_videos(video_urls: List[str], output_path: str) -> str:
    """
    将多个视频 URL 下载并拼接为一个视频文件
    """
    temp_files = []
    clips = []
    
    try:
        # 1. 下载所有视频到临时文件
        for url in video_urls:
            suffix = os.path.splitext(url)[1] or ".mp4"
            tf = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
            logger.info(f"Downloading video from {url} to {tf.name}")
            
            response = requests.get(url, stream=True)
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=8192):
                tf.write(chunk)
            tf.close()
            temp_files.append(tf.name)
            
            # 2. 创建 moviepy clip
            clips.append(VideoFileClip(tf.name))
        
        # 3. 拼接视频
        final_clip = concatenate_videoclips(clips, method="compose")
        final_clip.write_videofile(output_path, codec="libx244", audio_codec="aac")
        
        return output_path
        
    except Exception as e:
        logger.error(f"Error stitching videos: {e}")
        raise e
    finally:
        # 清理临时文件和资源
        for clip in clips:
            clip.close()
        for tf_path in temp_files:
            if os.path.exists(tf_path):
                os.remove(tf_path)
