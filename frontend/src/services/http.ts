import axios, { AxiosInstance, AxiosResponse, InternalAxiosRequestConfig } from 'axios';

// 定义标准后端返回结构
export interface ApiResponse<T = any> {
  success: boolean;
  data: T;
  message?: string;
}

class HttpService {
  private instance: AxiosInstance;

  constructor() {
    this.instance = axios.create({
      baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
      timeout: 30000, // 视频生成等操作可能较慢
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.setupInterceptors();
  }

  private setupInterceptors() {
    // 请求拦截器
    this.instance.interceptors.request.use(
      (config: InternalAxiosRequestConfig) => {
        // 模拟注入 Token (如果后续后端加了鉴权)
        const token = localStorage.getItem('token');
        if (token && config.headers) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => {
        return Promise.reject(error);
      }
    );

    // 响应拦截器
    this.instance.interceptors.response.use(
      (response: AxiosResponse<ApiResponse>) => {
        const { data } = response;
        if (data && data.success === false) {
          // 统一错误处理，可对接 toast 等 UI 组件
          console.error('Business Error:', data.message);
          return Promise.reject(new Error(data.message || 'Business Error'));
        }
        return response;
      },
      (error) => {
        // HTTP 错误处理
        const status = error.response?.status;
        if (status === 401) {
          console.error('Unauthorized, please login again.');
          // 可触发退出登录逻辑
        } else if (status >= 500) {
          console.error('Server error, please try again later.');
        }
        return Promise.reject(error);
      }
    );
  }

  public get<T>(url: string, params?: object): Promise<ApiResponse<T>> {
    return this.instance.get(url, { params }).then((res) => res.data);
  }

  public post<T>(url: string, data?: object): Promise<ApiResponse<T>> {
    return this.instance.post(url, data).then((res) => res.data);
  }
}

export const http = new HttpService();
