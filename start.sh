#!/bin/bash

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "=========================================="
echo "RSS Reader - 启动脚本"
echo "=========================================="
echo ""

# 启动后端
echo "[1/2] 正在启动后端服务..."
cd "$PROJECT_DIR/backend"

if [ ! -d "venv" ]; then
    echo "    创建虚拟环境..."
    python3 -m venv venv
fi

source venv/bin/activate

if [ ! -f "venv/bin/uvicorn" ]; then
    echo "    安装依赖..."
    pip install -r requirements.txt
fi

# 启动后端服务器
cd "$PROJECT_DIR/backend"
nohup python main.py > backend.log 2>&1 &
BACKEND_PID=$!
echo "    后端服务已启动，PID: $BACKEND_PID"
echo "    日志: backend/backend.log"

# 等待后端启动
sleep 3

# 启动前端
echo ""
echo "[2/2] 正在启动前端服务..."
cd "$PROJECT_DIR/frontend"

if [ ! -d "node_modules" ]; then
    echo "    安装前端依赖..."
    npm install
fi

# 启动前端开发服务器
cd "$PROJECT_DIR/frontend"
npm run dev > ../frontend.log 2>&1 &
FRONTEND_PID=$!
echo "    前端服务已启动，PID: $FRONTEND_PID"
echo "    日志: frontend.log"

sleep 2

echo ""
echo "=========================================="
echo "服务启动完成！"
echo "=========================================="
echo ""
echo "后端 API: http://localhost:8001"
echo "前端界面: http://localhost:3000"
echo ""
echo "后端进程: $BACKEND_PID (后端), $FRONTEND_PID (前端)"
echo ""
echo "停止服务: kill $BACKEND_PID $FRONTEND_PID"
echo "=========================================="

# 保存 PID
echo "$BACKEND_PID" > "$PROJECT_DIR/.pids"
echo "$FRONTEND_PID" >> "$PROJECT_DIR/.pids"
