#!/bin/bash

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "正在停止 RSS Reader 服务..."

if [ -f "$PROJECT_DIR/.pids" ]; then
    while read pid; do
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid"
            echo "已停止进程: $pid"
        fi
    done < "$PROJECT_DIR/.pids"
    rm -f "$PROJECT_DIR/.pids"
else
    # 尝试通过端口查找进程
    pids=$(lsof -ti:8001 -ti:3000 2>/dev/null)
    if [ -n "$pids" ]; then
        kill $pids 2>/dev/null
        echo "已停止端口 8001 和 3000 上的进程"
    fi
fi

# 额外清理
pkill -f "python main.py" 2>/dev/null || true
pkill -f "vite" 2>/dev/null || true

echo "服务已停止"
