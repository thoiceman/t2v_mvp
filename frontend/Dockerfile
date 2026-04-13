# Build stage
FROM node:18-alpine AS builder

WORKDIR /app

# 复制依赖配置
COPY package.json package-lock.json* ./
RUN npm ci || npm install

# 复制源代码并构建
COPY . .
RUN npm run build

# Serve stage
FROM nginx:alpine

# 复制自定义 Nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 复制构建后的静态文件
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]