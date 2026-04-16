import { http } from './http';

// --------- 类型声明 ---------

// 请求：基于简单想法
export interface StoryRequest {
  prompt: string;
}

// 响应：扩写后的提示词
export type ExpandScriptResponse = string;

// 响应：生成任务提交结果
export interface GenerateVideoResponse {
  id: number;
  status: string;
  expanded_prompt?: string;
  expanded_script?: string;
}

// 响应：分镜任务轮询状态查询
export interface TaskStatusResponse {
  id: number;
  task_type: 'video_gen' | 'storyboard' | 'keyframe' | 'video_segment';
  status: 'pending' | 'processing' | 'completed' | 'failed' | 'awaiting_review' | 'generating_video' | 'storyboard_generated';
  prompt: string;
  result: any;
  sub_tasks?: Array<{
    id: number;
    task_type: string;
    status: string;
    result: any;
  }>;
  created_at: string;
}

// --------- 接口服务 ---------

export const aiGenerationService = {
  /**
   * 基于简单想法扩写为专业视频脚本提示词
   */
  expandScript(params: StoryRequest) {
    return http.post<ExpandScriptResponse>('/ai/expand_script', params);
  },

  /**
   * 提交异步视频生成任务 (简单 T2V)
   */
  generateVideo(params: StoryRequest) {
    return http.post<GenerateVideoResponse>('/ai/generate_video', params);
  },

  /**
   * 提交异步分镜全流程任务 (T2I -> I2V)
   */
  generateStoryboard(params: StoryRequest) {
    return http.post<GenerateVideoResponse>('/ai/storyboard', params);
  },

  /**
   * 启动分镜关键帧生成
   */
  startKeyframes(taskId: number) {
    return http.post<any>(`/ai/storyboard/${taskId}/start_keyframes`, {});
  },

  /**
   * 审核分镜关键帧并启动视频生成
   */
  approveStoryboard(taskId: number) {
    return http.post<any>(`/ai/storyboard/${taskId}/approve`, {});
  },

  /**
   * 查询异步任务状态
   * @param taskId 任务ID
   */
  getTaskStatus(taskId: number) {
    return http.get<TaskStatusResponse>(`/ai/tasks/${taskId}`);
  },
};
