import React, { useState, useEffect } from 'react';
import { aiGenerationService, TaskStatusResponse } from '../services/api';
import { Loader2, Film, RefreshCw, AlertCircle, PlayCircle, Download } from 'lucide-react';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const VideoGenerator: React.FC = () => {
  const [prompt, setPrompt] = useState('');
  const [expandedPrompt, setExpandedPrompt] = useState('');
  
  // 状态管理
  const [isExpanding, setIsExpanding] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  
  // 轮询任务
  const [currentTaskId, setCurrentTaskId] = useState<number | null>(null);
  const [taskStatus, setTaskStatus] = useState<TaskStatusResponse | null>(null);

  // 处理扩写脚本
  const handleExpandScript = async () => {
    if (!prompt.trim() || prompt.length < 2) {
      setErrorMsg('请输入至少两个字的灵感提示词');
      return;
    }
    
    setErrorMsg('');
    setIsExpanding(true);
    
    try {
      const res = await aiGenerationService.expandScript({ prompt });
      if (res.success && res.data) {
        setExpandedPrompt(res.data);
      }
    } catch (err: any) {
      setErrorMsg(err.message || '扩写失败，请检查网络或后端配置');
    } finally {
      setIsExpanding(false);
    }
  };

  // 处理生成视频 (直接使用用户的输入，后端会自动扩写并提交)
  const handleGenerateVideo = async () => {
    if (!prompt.trim() || prompt.length < 2) {
      setErrorMsg('请输入至少两个字的灵感提示词');
      return;
    }
    
    setErrorMsg('');
    setIsGenerating(true);
    setTaskStatus(null);
    setExpandedPrompt('');
    
    try {
      const res = await aiGenerationService.generateVideo({ prompt });
      if (res.success && res.data) {
        setExpandedPrompt(res.data.expanded_prompt);
        setCurrentTaskId(res.data.id);
      }
    } catch (err: any) {
      setErrorMsg(err.message || '提交任务失败，请稍后再试');
      setIsGenerating(false);
    }
  };

  // 轮询逻辑
  useEffect(() => {
    let timer: number | undefined;

    const pollTaskStatus = async () => {
      if (!currentTaskId) return;

      try {
        const res = await aiGenerationService.getTaskStatus(currentTaskId);
        if (res.success && res.data) {
          setTaskStatus(res.data);
          
          const status = res.data.status;
          if (status === 'completed' || status === 'failed') {
            setIsGenerating(false);
            setCurrentTaskId(null); // 停止轮询
          } else {
            // 继续轮询
            timer = window.setTimeout(pollTaskStatus, 5000);
          }
        }
      } catch (err) {
        console.error('Polling error:', err);
        timer = window.setTimeout(pollTaskStatus, 5000); // 即使网络波动也继续尝试
      }
    };

    if (currentTaskId) {
      pollTaskStatus();
    }

    return () => {
      if (timer) clearTimeout(timer);
    };
  }, [currentTaskId]);

  return (
    <div className="max-w-4xl mx-auto p-6 bg-white rounded-xl shadow-lg mt-10">
      <div className="flex items-center space-x-3 mb-8 border-b pb-4">
        <Film className="w-8 h-8 text-primary" />
        <h1 className="text-3xl font-bold text-gray-800">T2V MVP 视频生成</h1>
      </div>

      <div className="space-y-6">
        {/* 输入区 */}
        <div className="bg-gray-50 p-6 rounded-xl border border-gray-100">
          <label className="block text-sm font-semibold text-gray-700 mb-2">
            输入您的创意灵感
          </label>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            disabled={isGenerating || isExpanding}
            placeholder="例如：一只戴着墨镜的柴犬在赛博朋克风格的城市街道上滑滑板，霓虹灯闪烁..."
            className="w-full p-4 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary focus:border-transparent transition-all disabled:bg-gray-100 min-h-[120px] resize-y text-gray-800"
          />
          
          <div className="flex justify-end space-x-4 mt-4">
            <button
              onClick={handleExpandScript}
              disabled={isGenerating || isExpanding || !prompt.trim()}
              className="flex items-center px-4 py-2 text-sm font-medium text-gray-600 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary disabled:opacity-50 transition-colors"
            >
              {isExpanding ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <RefreshCw className="w-4 h-4 mr-2" />}
              AI 剧本扩写
            </button>
            <button
              onClick={handleGenerateVideo}
              disabled={isGenerating || !prompt.trim()}
              className={cn(
                "flex items-center px-6 py-2 text-sm font-medium text-white rounded-lg focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary transition-all shadow-md",
                isGenerating ? "bg-primary/70 cursor-not-allowed" : "bg-primary hover:bg-primary-dark hover:shadow-lg transform hover:-translate-y-0.5"
              )}
            >
              {isGenerating ? (
                <>
                  <Loader2 className="w-5 h-5 mr-2 animate-spin" />
                  生成中...
                </>
              ) : (
                <>
                  <PlayCircle className="w-5 h-5 mr-2" />
                  一键生成大片
                </>
              )}
            </button>
          </div>
        </div>

        {/* 错误提示 */}
        {errorMsg && (
          <div className="p-4 bg-red-50 border-l-4 border-red-500 rounded-r-lg flex items-start animate-in fade-in slide-in-from-top-2">
            <AlertCircle className="w-5 h-5 text-red-500 mr-3 mt-0.5 flex-shrink-0" />
            <p className="text-red-700 text-sm">{errorMsg}</p>
          </div>
        )}

        {/* 扩写结果展示 */}
        {expandedPrompt && (
          <div className="bg-blue-50/50 p-6 rounded-xl border border-blue-100 animate-in fade-in slide-in-from-bottom-4">
            <h3 className="text-sm font-semibold text-blue-800 mb-3 flex items-center">
              <span className="w-2 h-2 rounded-full bg-blue-500 mr-2"></span>
              导演级分镜脚本 (AI 自动优化)
            </h3>
            <p className="text-gray-700 text-sm leading-relaxed whitespace-pre-wrap italic bg-white p-4 rounded border border-blue-50">
              {expandedPrompt}
            </p>
          </div>
        )}

        {/* 任务状态面板 */}
        {(isGenerating || taskStatus) && (
          <div className="border border-gray-200 rounded-xl overflow-hidden shadow-sm animate-in zoom-in-95 duration-300">
            <div className="bg-gray-50 px-6 py-4 border-b border-gray-200 flex justify-between items-center">
              <h3 className="font-semibold text-gray-800">
                任务看板
                {taskStatus?.id && <span className="ml-2 text-xs font-mono text-gray-500 bg-gray-200 px-2 py-1 rounded">ID: {taskStatus.id}</span>}
              </h3>
              
              {/* 状态标签 */}
              {isGenerating && <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-yellow-100 text-yellow-800 border border-yellow-200"><Loader2 className="w-3 h-3 mr-1 animate-spin" /> 处理中...</span>}
              {taskStatus?.status === 'completed' && <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-green-100 text-green-800 border border-green-200">✅ 渲染完成</span>}
              {taskStatus?.status === 'failed' && <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-red-100 text-red-800 border border-red-200">❌ 生成失败</span>}
            </div>

            <div className="p-6 bg-white min-h-[300px] flex flex-col items-center justify-center relative">
              {/* 进度动画 */}
              {isGenerating && (
                <div className="text-center w-full max-w-md">
                  <div className="relative w-24 h-24 mx-auto mb-6">
                    <div className="absolute inset-0 border-4 border-gray-100 rounded-full"></div>
                    <div className="absolute inset-0 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
                    <Film className="absolute inset-0 m-auto w-8 h-8 text-primary animate-pulse" />
                  </div>
                  <p className="text-gray-600 font-medium mb-2">正在云端渲染视频帧，请耐心等待</p>
                  <p className="text-xs text-gray-400">通常需要 1-5 分钟，您可以离开此页面，任务会在后台继续</p>
                  
                  {/* 进度条模拟 */}
                  <div className="w-full h-2 bg-gray-100 rounded-full mt-6 overflow-hidden">
                    <div className="h-full bg-primary/60 rounded-full animate-[progress_10s_ease-in-out_infinite]"></div>
                  </div>
                </div>
              )}

              {/* 成功：展示视频 */}
              {taskStatus?.status === 'completed' && taskStatus.result?.video_url && (
                <div className="w-full animate-in fade-in zoom-in duration-500">
                  <div className="aspect-video bg-black rounded-lg overflow-hidden shadow-inner relative group">
                    <video 
                      src={taskStatus.result.video_url} 
                      controls 
                      autoPlay
                      loop
                      className="w-full h-full object-cover"
                    >
                      您的浏览器不支持 video 标签。
                    </video>
                  </div>
                  <div className="mt-4 flex justify-center">
                    <a 
                      href={taskStatus.result.video_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center px-4 py-2 text-sm font-medium text-primary bg-blue-50 rounded-lg hover:bg-blue-100 transition-colors border border-blue-100"
                    >
                      <Download className="w-4 h-4 mr-2" />
                      下载高清源文件
                    </a>
                  </div>
                </div>
              )}

              {/* 失败：展示原因 */}
              {taskStatus?.status === 'failed' && (
                <div className="text-center max-w-md animate-in fade-in">
                  <div className="w-16 h-16 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
                    <AlertCircle className="w-8 h-8 text-red-500" />
                  </div>
                  <h4 className="text-lg font-medium text-gray-900 mb-2">生成被中断</h4>
                  <p className="text-gray-600 bg-gray-50 p-4 rounded-lg text-sm border border-gray-200">
                    {taskStatus.result?.error || '未知内部错误，请检查 API Key 配置或重试'}
                  </p>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default VideoGenerator;
