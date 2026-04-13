import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { TaskStatusResponse } from '../services/api';

interface AppState {
  historyTasks: TaskStatusResponse[];
  addTask: (task: TaskStatusResponse) => void;
  updateTask: (task: TaskStatusResponse) => void;
  clearHistory: () => void;
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      historyTasks: [],
      addTask: (task) =>
        set((state) => ({
          // 限制历史记录最多 50 条
          historyTasks: [task, ...state.historyTasks].slice(0, 50),
        })),
      updateTask: (updatedTask) =>
        set((state) => ({
          historyTasks: state.historyTasks.map((t) =>
            t.id === updatedTask.id ? updatedTask : t
          ),
        })),
      clearHistory: () => set({ historyTasks: [] }),
    }),
    {
      name: 't2v-mvp-video-storage', // 缓存至 localStorage
    }
  )
);
