import React, { useState, useEffect } from 'react';
import { aiGenerationService, TaskStatusResponse } from '../services/api';
import { Loader2, Film, RefreshCw, AlertCircle, PlayCircle, Download, BookOpen, Clock, Layout, Video } from 'lucide-react';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const VideoGenerator: React.FC = () => {
  const [prompt, setPrompt] = useState('');
  const [expandedPrompt, setExpandedPrompt] = useState('');
  const [workflow, setWorkflow] = useState<'simple' | 'advanced'>('advanced');
  
  // 状态管理
  const [isExpanding, setIsExpanding] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  
  // 轮询任务
  const [currentTaskId, setCurrentTaskId] = useState<number | null>(null);
  const [taskStatus, setTaskStatus] = useState<TaskStatusResponse | null>(null);

  // 辅助状态：是否所有关键帧都已生成完毕
  const allKeyframesDone = taskStatus?.sub_tasks?.length ? 
    taskStatus.sub_tasks.every(sub => sub.status === 'completed' || sub.status === 'failed') : 
    false;

  // 处理生成视频
  const handleGenerate = async () => {
    if (!prompt.trim() || prompt.length < 2) {
      setErrorMsg('请输入至少两个字的灵感提示词');
      return;
    }
    
    setErrorMsg('');
    setIsGenerating(true);
    setTaskStatus(null);
    setExpandedPrompt('');
    
    try {
      const res = workflow === 'simple' 
        ? await aiGenerationService.generateVideo({ prompt })
        : await aiGenerationService.generateStoryboard({ prompt });
        
      if (res.success && res.data) {
        if (workflow === 'simple') {
          setExpandedPrompt(res.data.expanded_prompt || '');
        } else {
          setExpandedPrompt(res.data.expanded_script || '');
        }
        setCurrentTaskId(res.data.id);
      }
    } catch (err: any) {
      setErrorMsg(err.message || '提交任务失败，请稍后再试');
      setIsGenerating(false);
    }
  };

  // 轮询状态时的处理
  useEffect(() => {
    if (taskStatus?.result?.expanded_script) {
      setExpandedPrompt(taskStatus.result.expanded_script || '');
    }
  }, [taskStatus]);

  // 启动关键帧生成
  const handleStartKeyframes = async () => {
    if (!currentTaskId) return;
    try {
      setIsGenerating(true);
      await aiGenerationService.startKeyframes(currentTaskId);
      // 重新开始轮询
      setCurrentTaskId(currentTaskId);
    } catch (err: any) {
      setErrorMsg(err.message || '启动失败');
    }
  };

  // 审核通过并生成视频
  const handleApprove = async () => {
    if (!currentTaskId) return;
    try {
      setIsGenerating(true);
      await aiGenerationService.approveStoryboard(currentTaskId);
      // 重新开始轮询
      setCurrentTaskId(currentTaskId);
    } catch (err: any) {
      setErrorMsg(err.message || '审核失败');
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
          const isAllKeyframesDone = res.data.sub_tasks?.length ? 
            res.data.sub_tasks.every((sub: any) => sub.status === 'completed' || sub.status === 'failed') : 
            false;

          if (status === 'completed' || status === 'failed') {
            setIsGenerating(false);
            setCurrentTaskId(null); // 停止轮询
          } else if (status === 'storyboard_generated' || (status === 'awaiting_review' && isAllKeyframesDone)) {
            setIsGenerating(false); // 关键帧全部生成完毕或剧本已生成，停止加载状态，等待用户操作
            // 继续轮询，以防后台有其他状态变化，或者用户点击了启动
            timer = window.setTimeout(pollTaskStatus, 5000);
          } else {
            // 继续轮询 (processing, awaiting_review 等)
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

      <div className="space-y-10 pb-20">
        {/* 1. 输入区 (Chat Box Style) */}
        <div className="bg-white p-6 rounded-3xl border border-gray-100 shadow-sm hover:shadow-md transition-all">
          <div className="flex items-center space-x-3 mb-6">
            <button
              onClick={() => setWorkflow('advanced')}
              className={cn(
                "px-5 py-2.5 rounded-2xl text-sm font-bold transition-all",
                workflow === 'advanced' ? "bg-primary text-white shadow-xl scale-105" : "bg-gray-50 text-gray-400 hover:bg-gray-100"
              )}
            >
              分镜工作流 (推荐)
            </button>
            <button
              onClick={() => setWorkflow('simple')}
              className={cn(
                "px-5 py-2.5 rounded-2xl text-sm font-bold transition-all",
                workflow === 'simple' ? "bg-primary text-white shadow-xl scale-105" : "bg-gray-50 text-gray-400 hover:bg-gray-100"
              )}
            >
              极速 T2V
            </button>
          </div>
          
          <div className="relative group">
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              disabled={isGenerating}
              placeholder={workflow === 'advanced' ? "输入您的营销创意，我们将为您创作分镜脚本..." : "描述您想生成的视频画面..."}
              className="w-full p-6 bg-gray-50 border-none rounded-3xl focus:ring-2 focus:ring-primary/10 transition-all disabled:opacity-50 min-h-[160px] resize-none text-gray-800 placeholder:text-gray-400 text-lg leading-relaxed shadow-inner"
            />
            <div className="absolute bottom-5 right-5 flex space-x-3">
              <button
                onClick={handleGenerate}
                disabled={isGenerating || !prompt.trim()}
                className={cn(
                  "flex items-center px-10 py-4 text-base font-black text-white rounded-2xl focus:outline-none transition-all shadow-2xl",
                  isGenerating ? "bg-gray-300 cursor-not-allowed" : "bg-primary hover:bg-primary-dark hover:scale-105 active:scale-95"
                )}
              >
                {isGenerating ? (
                  <>
                    <Loader2 className="w-6 h-6 mr-2 animate-spin" />
                    处理中
                  </>
                ) : (
                  <>
                    <PlayCircle className="w-6 h-6 mr-2" />
                    {workflow === 'advanced' ? '开始创作' : '一键生成'}
                  </>
                )}
              </button>
            </div>
          </div>
        </div>

        {/* 2. 错误提示 (临时) */}
        {errorMsg && (
          <div className="p-5 bg-red-50 border-l-4 border-red-500 rounded-2xl flex items-start animate-in fade-in slide-in-from-top-2">
            <AlertCircle className="w-6 h-6 text-red-500 mr-3 mt-0.5 flex-shrink-0" />
            <p className="text-red-700 text-sm font-bold">{errorMsg}</p>
          </div>
        )}

        {/* 3. 已生成的内容区域 (History / Assets) */}
        <div className="space-y-12">
          {/* A. 最终生成的视频 (置于内容区最上方) */}
          {taskStatus?.status === 'completed' && taskStatus.result?.video_url && (
            <div className="w-full space-y-6 animate-in fade-in zoom-in duration-1000">
              <div className="flex items-center space-x-3 text-green-600">
                <div className="p-3 bg-green-50 rounded-2xl"><PlayCircle className="w-6 h-6" /></div>
                <h4 className="font-black text-2xl tracking-tight">成片已就绪</h4>
              </div>
              <div className="aspect-video bg-black rounded-[2.5rem] overflow-hidden shadow-[0_35px_60px_-15px_rgba(0,0,0,0.3)] relative group ring-8 ring-white">
                <video src={taskStatus.result.video_url} controls autoPlay loop className="w-full h-full object-cover" />
              </div>
              <div className="flex justify-center mt-8">
                <a 
                  href={taskStatus.result.video_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center px-10 py-4 text-base font-black text-white bg-green-600 rounded-2xl hover:bg-green-700 transition-all shadow-2xl hover:scale-105 active:scale-95"
                >
                  <Download className="w-5 h-5 mr-2" /> 下载高清原片 (MP4)
                </a>
              </div>
            </div>
          )}

          {/* B. 扩写剧本正文 */}
          {expandedPrompt && (
            <div className="bg-white p-10 rounded-[2rem] border border-gray-100 shadow-sm animate-in fade-in slide-in-from-bottom-8 duration-700">
              <div className="flex items-center space-x-3 mb-8 text-blue-600">
                <div className="p-3 bg-blue-50 rounded-2xl"><BookOpen className="w-6 h-6" /></div>
                <h3 className="text-xl font-black tracking-tight">导演级叙事剧本</h3>
              </div>
              <p className="text-gray-700 text-xl leading-[2.2] whitespace-pre-wrap font-serif italic border-l-8 border-blue-50 pl-8 py-2">
                {expandedPrompt}
              </p>
            </div>
          )}

          {/* C. 分镜规划卡片 */}
          {taskStatus?.task_type === 'storyboard' && taskStatus.result && (
            <div className="space-y-8 animate-in fade-in duration-1000">
              <div className="flex justify-between items-center border-b border-gray-100 pb-6">
                <div className="flex items-center space-x-3 text-primary">
                  <div className="p-3 bg-blue-50 rounded-2xl"><Layout className="w-6 h-6" /></div>
                  <h4 className="font-black text-xl tracking-tight">视觉分镜规划</h4>
                </div>
                {taskStatus.status === 'storyboard_generated' && (
                  <button
                    onClick={handleStartKeyframes}
                    className="bg-primary hover:bg-primary-dark text-white px-8 py-3 rounded-2xl text-base font-black shadow-2xl transition-all hover:scale-105 active:scale-95 flex items-center"
                  >
                    <Video className="w-5 h-5 mr-2" />
                    确认剧本并生成关键帧
                  </button>
                )}
              </div>

              {/* 剧本摘要面板 */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="bg-gray-50/50 p-6 rounded-[1.5rem] border border-gray-100/50 flex flex-col">
                  <span className="text-[10px] text-gray-400 font-black uppercase tracking-widest mb-2">镜头总数</span>
                  <span className="text-3xl font-black text-gray-800">{taskStatus.result.shots?.length || 0} <span className="text-sm font-bold text-gray-400">镜</span></span>
                </div>
                <div className="bg-gray-50/50 p-6 rounded-[1.5rem] border border-gray-100/50 flex flex-col">
                  <span className="text-[10px] text-gray-400 font-black uppercase tracking-widest mb-2">预计时长</span>
                  <span className="text-3xl font-black text-gray-800">{taskStatus.result.project?.duration_sec || 0} <span className="text-sm font-bold text-gray-400">秒</span></span>
                </div>
                <div className="bg-gray-50/50 p-6 rounded-[1.5rem] border border-gray-100/50 flex flex-col">
                  <span className="text-[10px] text-gray-400 font-black uppercase tracking-widest mb-2">画面比例</span>
                  <span className="text-3xl font-black text-gray-800">{taskStatus.result.project?.aspect_ratio || '9:16'}</span>
                </div>
              </div>

              {/* 分镜卡片列表 */}
              <div className="space-y-6">
                {taskStatus.result.shots?.map((shot: any, idx: number) => (
                  <div key={shot.id} className="bg-white border border-gray-100 rounded-[2rem] overflow-hidden shadow-sm hover:shadow-xl transition-all group">
                    <div className="bg-gray-50/30 px-8 py-4 flex justify-between items-center border-b border-gray-100">
                      <span className="text-xs font-black text-gray-300 tracking-[0.2em]">镜头 {idx + 1}</span>
                      <div className="flex items-center text-xs font-black text-gray-500 bg-white px-4 py-1.5 rounded-full shadow-sm border border-gray-50">
                        <Clock className="w-3.5 h-3.5 mr-1.5 text-primary" /> {shot.duration_sec}秒
                      </div>
                    </div>
                    <div className="p-8 grid grid-cols-1 md:grid-cols-2 gap-12">
                      <div className="space-y-6">
                        <div className="space-y-2">
                          <span className="text-[10px] font-black text-primary/40 uppercase tracking-[0.3em]">画面描述</span>
                          <p className="text-gray-800 font-bold text-lg leading-relaxed">{shot.scene}</p>
                        </div>
                        <div className="space-y-2">
                          <span className="text-[10px] font-black text-primary/40 uppercase tracking-[0.3em]">核心主体</span>
                          <p className="text-gray-800 font-bold text-lg leading-relaxed">{shot.subject}</p>
                        </div>
                      </div>
                      <div className="space-y-6">
                        <div className="grid grid-cols-2 gap-6">
                          <div className="space-y-2">
                            <span className="text-[10px] font-black text-gray-300 uppercase tracking-[0.2em]">构图设计</span>
                            <p className="text-sm text-gray-600 font-black">{shot.composition}</p>
                          </div>
                          <div className="space-y-2">
                            <span className="text-[10px] font-black text-gray-300 uppercase tracking-[0.2em]">运镜方式</span>
                            <p className="text-sm text-gray-600 font-black">{shot.shot_motion}</p>
                          </div>
                        </div>
                        {(shot.voiceover || shot.lines) && (
                          <div className="bg-blue-50/20 p-6 rounded-2xl border border-blue-50/50 space-y-3">
                            {shot.voiceover && (
                              <div className="flex items-start space-x-3">
                                <div className="w-1.5 h-1.5 rounded-full bg-blue-400 mt-2 flex-shrink-0" />
                                <p className="text-sm text-blue-800/80 italic leading-relaxed">“{shot.voiceover}”</p>
                              </div>
                            )}
                            {shot.lines && (
                              <div className="flex items-start space-x-3">
                                <div className="w-1.5 h-1.5 rounded-full bg-purple-400 mt-2 flex-shrink-0" />
                                <p className="text-sm text-purple-900 font-black">【台词】{shot.lines}</p>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* 4. 正在进行的任务状态 (Active Tasks / Progress) */}
        {(isGenerating || (taskStatus && taskStatus.status !== 'completed' && taskStatus.status !== 'failed')) && (
          <div className="bg-gray-50/30 p-10 rounded-[2.5rem] border-2 border-dashed border-gray-100 mt-16 animate-in fade-in duration-1000">
            <div className="max-w-2xl mx-auto space-y-12">
              {/* T2I 关键帧生成阶段 或 视频渲染阶段 (均展示关键帧) */}
              {taskStatus?.task_type === 'storyboard' && 
               ['processing', 'awaiting_review', 'generating_video'].includes(taskStatus.status) && (
                <div className="space-y-10">
                  <div className="flex justify-between items-center">
                    <div className="space-y-1">
                      <h4 className="font-black text-xl text-gray-800 flex items-center">
                        {taskStatus.status !== 'awaiting_review' && <Loader2 className="w-5 h-5 mr-3 animate-spin text-primary" />}
                        {taskStatus.status === 'generating_video' ? '视频渲染进行中' : (allKeyframesDone ? '关键帧生成已完成' : '关键帧生成进度')}
                      </h4>
                      <p className="text-xs text-gray-400 font-bold ml-8 uppercase tracking-widest">
                        {taskStatus.status === 'generating_video' ? '正在基于关键帧合成视频' : (allKeyframesDone ? '画面帧已就绪，请审核' : '正在渲染电影级画面帧')}
                      </p>
                    </div>
                    {taskStatus.status === 'awaiting_review' && (
                      <button
                        onClick={handleApprove}
                        className="bg-green-600 hover:bg-green-700 text-white px-8 py-3 rounded-2xl text-sm font-black shadow-2xl transition-all hover:scale-105 active:scale-95 flex items-center"
                      >
                        <PlayCircle className="w-4 h-4 mr-2" /> 确认并开始视频合成
                      </button>
                    )}
                  </div>
                  
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
                    {taskStatus.sub_tasks?.map((sub, idx) => (
                      <div key={sub.id} className="relative aspect-[9/16] bg-white rounded-3xl overflow-hidden border-4 border-white shadow-xl group">
                        {sub.result?.image_url ? (
                          <>
                            <img src={sub.result.image_url} alt={`镜头 ${idx+1}`} className="w-full h-full object-cover transition-transform duration-700 group-hover:scale-110" />
                            <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent flex items-end p-4">
                              <span className="text-[10px] font-black text-white uppercase tracking-widest">镜头 {idx + 1} 已就绪</span>
                            </div>
                          </>
                        ) : (
                          <div className="w-full h-full flex flex-col items-center justify-center space-y-3">
                            <div className="relative">
                              <div className="w-10 h-10 border-2 border-gray-100 rounded-full animate-ping" />
                              <Loader2 className="w-6 h-6 text-primary animate-spin absolute inset-0 m-auto" />
                            </div>
                            <span className="text-[10px] font-black text-gray-300 uppercase tracking-widest">处理中</span>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* I2V 视频渲染阶段 (展示进度条和文案) */}
              {taskStatus?.status === 'generating_video' && (
                <div className="space-y-8 text-center pt-8 border-t border-gray-100">
                  <div className="relative w-24 h-24 mx-auto">
                    <div className="absolute inset-0 border-4 border-primary/5 rounded-full"></div>
                    <div className="absolute inset-0 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
                    <Film className="absolute inset-0 m-auto w-10 h-10 text-primary animate-pulse" />
                  </div>
                  <div className="space-y-3">
                    <h5 className="font-black text-2xl text-gray-800 tracking-tight">注入灵魂：视频动态渲染中</h5>
                    <p className="text-gray-400 font-bold text-sm leading-relaxed max-w-md mx-auto">
                      正在通过 I2V 物理引擎为画面注入生命，预计需要 2-5 分钟。您可以离开页面，任务将在云端自动完成。
                    </p>
                  </div>
                  <div className="w-full h-3 bg-gray-100 rounded-full overflow-hidden ring-8 ring-white shadow-inner">
                    <div className="h-full bg-primary/60 rounded-full animate-[progress_20s_ease-in-out_infinite]"></div>
                  </div>
                </div>
              )}

              {/* 初步加载状态 */}
              {isGenerating && !taskStatus && (
                <div className="space-y-8 py-16 text-center">
                  <div className="w-20 h-20 bg-primary/5 rounded-full flex items-center justify-center mx-auto mb-6 relative">
                    <div className="absolute inset-0 bg-primary/10 rounded-full animate-ping" />
                    <Loader2 className="w-10 h-10 text-primary animate-spin" />
                  </div>
                  <div className="space-y-3">
                    <h5 className="font-black text-2xl text-gray-800 tracking-tight">AI 正在深度构思</h5>
                    <p className="text-gray-400 font-bold text-sm uppercase tracking-[0.2em]">Brainstorming Storyboard Logic...</p>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* 5. 失败提示 (底部固定显示) */}
        {taskStatus?.status === 'failed' && (
          <div className="bg-red-50 p-10 rounded-[2.5rem] border border-red-100 text-center max-w-2xl mx-auto mt-16 animate-in zoom-in-95">
            <div className="w-20 h-20 bg-white rounded-full flex items-center justify-center mx-auto mb-6 shadow-xl">
              <AlertCircle className="w-10 h-10 text-red-500" />
            </div>
            <h4 className="text-2xl font-black text-red-900 mb-3 tracking-tight">生成过程中断</h4>
            <div className="text-red-700 bg-white/60 p-6 rounded-2xl text-base font-bold leading-relaxed border border-red-100/50 shadow-inner">
              {taskStatus.result?.error || '系统内部发生异常，请检查网络连接或 API 配额。'}
            </div>
            <button 
              onClick={() => {setTaskStatus(null); setCurrentTaskId(null); setIsGenerating(false);}}
              className="mt-8 px-8 py-3 text-sm font-black text-red-600 hover:bg-red-100/50 rounded-xl transition-all border-2 border-red-100"
            >
              重置并尝试新灵感
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default VideoGenerator;
