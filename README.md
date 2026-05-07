# 番茄钟 (Tomato Clock)

一个简洁优雅的桌面番茄钟软件，基于 Python + tkinter 构建。

## 功能

- **三种模式**：专注（25分钟）、短休息（5分钟）、长休息（15分钟）
- **圆形进度条**：可视化显示剩余时间
- **自动切换**：专注结束后自动建议休息，休息结束后自动回到专注
- **今日统计**：记录完成的番茄数和专注总时长
- **始终置顶**：可让窗口保持在最前端
- **长休息提示**：每完成 4 个番茄，自动建议 15 分钟长休息

## 运行要求

- Python 3.6+
- 无需额外依赖（仅使用 Python 内置库）

## 启动方式

### Windows
双击 `start.bat`，或在命令行运行：
```bash
python tomato_clock.py
```

### macOS / Linux
```bash
python3 tomato_clock.py
```

## 打包成可执行文件（可选）

如果你想在没有 Python 环境的电脑上运行，可以用 PyInstaller 打包：

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name TomatoClock tomato_clock.py
```

打包后的文件在 `dist/TomatoClock.exe`（Windows）或 `dist/TomatoClock`（Mac/Linux）。
