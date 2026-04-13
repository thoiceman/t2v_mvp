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
  status: string; // 'pending'
  expanded_prompt: string;
}

// 响应：任务轮询状态查询
export interface TaskStatusResponse {
  id: number;
  task_type: string; // 'video_gen'
  status: 'pending' | 'processing' | 'completed' | 'failed';
  prompt: string;
  result: {
    dashscope_task_id?: string;
    video_url?: string;
    error?: string;
  } | null;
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
   * 提交异步视频生成任务
   */
  generateVideo(params: StoryRequest) {
    return http.post<GenerateVideoResponse>('/ai/generate_video', params);
  },

  /**
   * 查询异步任务状态
   * @param taskId 任务ID
   */
  getTaskStatus(taskId: number) {
    return http.get<TaskStatusResponse>(`/ai/tasks/${taskId}`);
  },
};
