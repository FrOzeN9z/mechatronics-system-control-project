此目录放「从 PrusaSlicer / OrcaSlicer 导出的 .ini 工艺配置」，供 print_host 调用外部切片器时使用。

操作示例（PrusaSlicer）：
1. 在软件里调好层高、温度、速度等。
2. 文件 → 导出 → 导出配置…，保存为 *.ini 到本目录。
3. 在 print_host 菜单「切片器」→「设置路径…」中，将「工艺配置」指向该 .ini。

OrcaSlicer 类似：文件 → 导出 → 导出配置。

控制台程序路径一般为：
- PrusaSlicer: C:\Program Files\PrusaSlicer\prusa-slicer-console.exe
- OrcaSlicer: 安装目录下的 orca-slicer-console.exe（名称以实际安装为准）
