
[list2dt]

- print_arm/                                    | 仓库根：六轴机械臂 FDM — 固件运动执行 + 上位机编排（目标：臂执行 XYZ，挤出可第二路）

  - .vscode/                                    | 工作区编辑器配置（根目录）

  - arm_motion/                                 | **机械臂运动执行核心库**（Python 包根目录：`PYTHONPATH` 指向此处）

    - arm_motion/                               | 可导入包 `arm_motion`

      - __init__.py                             | 包说明与版本

      - planning/                               | 路径/工艺数据结构（对接切片与 G-code）

        - __init__.py                           | 导出 `PrintSegment`

        - segment.py                            | 单段 `PrintSegment`（x,y,z + e_mm 占位）

      - io/                                     | 与 `robot` USART 协议对齐的串口客户端

        - __init__.py                           | 导出 `RobotClient`、`SerialConfig` 等

        - robot_client.py                       | 阻塞发送、`auto`/`soft_reset` 等与 `robot_cmd.c` 一致

      - pipeline/                               | **占位**：G-code → 段序列 → 机械臂下发（待 `print_host` 接入）

        - __init__.py                           | 导出占位 API

        - motion_executor.py                    | `segments_from_gcode_lines`（未实现，明确后续接法）

    - examples/                                 | 原 fdm_host 课程脚本（串口连接、折线、`PrintSegment` 演示）

      - lesson_01_connect.py                    | 列举串口、连接、`soft_reset`

      - lesson_02_line_path.py                  | 多点 `auto` 折线

      - lesson_03_fdm_segments.py               | 按段运动 + `e_mm` 日志（挤出未下发）

    - requirements.txt                          | `pyserial` 等

    - README.md                                 | 本库在工程中的角色与运行方式

  - fdm_host/                                   | **兼容入口**：README 说明迁移；脚本转发到 `arm_motion/examples`

    - _forward_example.py                       | 内部：runpy 转发到 `../arm_motion/examples/`

    - lesson_01_connect.py … lesson_03        | 薄封装，调用 `_forward_example`

    - robot_client.py / process/segment.py      | 重导出 `arm_motion`（自动把 `print_arm/arm_motion` 加入 `sys.path`）

    - requirements.txt                          | `-r ../arm_motion/requirements.txt`

    - README.md                                 | 指向 `arm_motion` 为主

    - .gitignore                                | Git 忽略规则

  - print_host/                                 | PySide6 图形宿主：切片、Marlin、G-code 预览；**打印流水线待接 `arm_motion.pipeline`**

    - print_host/                               | 可执行 Python 包（`python -m print_host`）

      - widgets/                                | 主窗口各功能面板与对话框

        - __init__.py                           | 聚合导出常用 Widget

        - connection_panel.py                   | 串口连接、设备选择与基础连接控制

        - jog_panel.py                          | 手动点动 / 增量移动

        - extruder_panel.py                     | 挤出机相关控制与显示

        - temperature_panel.py                  | 热端/热床温度读取与目标设置（Marlin 风格解析）

        - gcode_console.py                      | G 代码发送、终端日志与原始行交互

        - gcode_xy_preview.py                   | G 代码路径在 XY 平面上的简易预览

        - print_job_panel.py                    | 打印任务：打开文件、开始/暂停等流程

        - slicer_settings_dialog.py             | 切片器可执行文件与工艺配置路径设置

      - tools/                                  | 辅助脚本与示意图生成（非运行期必需）

        - __init__.py                           | 包初始化

        - capture_ppt.py                        | 与演示/抓图相关的工具脚本

        - robot_diagrams.py                     | 机械臂示意图生成辅助

      - __init__.py                             | 包版本/元信息

      - __main__.py                             | 模块入口：启动 Qt 应用

      - app.py                                  | `QApplication` 生命周期与主窗口装配

      - main_window.py                          | 主窗口：菜单、分栏、各面板与切片器集成

      - serial_io.py                            | 串口读写、按行帧封装、Marlin 应答链接基类

      - device_link.py                          | `PrintDeviceHub` / `RobotArmSerialLink`：机械臂文本协议封装

      - marlin_parse.py                         | Marlin 风格应答解析（如温度行）

      - slicer_config.py                        | 切片器路径与 ini 配置的持久化模型

      - slicer_runner.py                        | 调用外部 PrusaSlicer/Orca 控制台进行切片

    - demo_assets/                              | 示例资源

      - sample_demo.gcode                       | 示例 G 代码供界面加载/演示

    - requirements.txt                          | print_host 依赖（PySide6、pyserial 等）

    - run_print_host.ps1                        | Windows 下用 Python 3.12 创建 `.venv312` 并启动宿主

    - app/                                      | 空目录（占位，当前无内容）

  - robot/                                      | STM32F407 工程：FreeRTOS + HAL，机械臂控制与通信

    - Core/                                     | 应用与 CubeMX 生成核心代码

      - Inc/                                    | 头文件

        - main.h                                | 主头文件与全局声明

        - stm32f4xx_hal_conf.h                  | HAL 模块裁剪配置

        - stm32f4xx_it.h                        | 中断服务例程声明

        - FreeRTOSConfig.h                      | FreeRTOS 内核配置

        - gpio.h / usart.h / dma.h / can.h / rng.h | 外设句柄与初始化接口声明

        - robot.h                               | 机械臂状态机与运动控制对外接口

        - robot_cmd.h                           | 串口/命令解析与 `auto` 等指令处理

        - robot_kinematics.h                    | 运动学（正/逆解等）声明

        - Emm_V5.h                              | Emm V5 步进/伺服驱动相关接口

        - esp8266_mqtt.h                        | ESP8266 MQTT 网络模块接口

      - Src/                                    | 源文件

        - main.c                                | 程序入口：`HAL_Init`、外设与任务创建

        - freertos.c                            | FreeRTOS 任务与钩子实现

        - system_stm32f4xx.c                    | 系统时钟与复位后 CMSIS 初始化

        - stm32f4xx_it.c                        | 中断服务函数实现

        - stm32f4xx_hal_msp.c                   | HAL MSP 初始化（底层 GPIO/DMA 等）

        - stm32f4xx_hal_timebase_tim.c          | HAL 时基（定时器为 RTOS 提供 tick）

        - gpio.c / usart.c / dma.c / can.c / rng.c | 各外设 CubeMX 生成初始化代码

        - syscalls.c / sysmem.c                 | newlib 系统调用与堆实现（工具链支持）

        - robot.c                               | 机械臂控制主逻辑（大文件，运动与状态核心）

        - robot_cmd.c                           | 文本命令解析、与上位机协议对齐

        - robot_kinematics.c                    | 运动学计算实现

        - Emm_V5.c                              | Emm V5 驱动通信与控制

        - esp8266_mqtt.c                        | WiFi/MQTT 数据通路（若硬件启用）

      - Startup/                                | 启动汇编

        - startup_stm32f407vetx.s               | 复位向量与启动栈、进入 `main`

    - Drivers/                                  | ST 官方：CMSIS 与 STM32F4xx HAL 驱动源码

    - Middlewares/                              | 第三方中间件（主要为 FreeRTOS 源码与移植）

    - demo_assets/                              | 固件侧演示占位（如 `.gitkeep`）

    - .vscode/                                  | robot 子工程编辑器配置

    - .settings/                                | Eclipse/STM32CubeIDE 语言与项目设置

    - robot.ioc                                 | STM32CubeMX 工程文件（引脚与外设配置源）

    - STM32F407VETX_FLASH.ld                    | 链接脚本：Flash 布局

    - STM32F407VETX_RAM.ld                      | 链接脚本：RAM 调试布局

    - README.md / README.en.md                  | 项目说明（模板/双语占位）

  - slicer_profiles/                            | 从 PrusaSlicer/OrcaSlicer 导出的 `.ini` 工艺配置存放处

    - README.txt                                | 如何导出 ini 并在 print_host 中指向该目录的说明

  - gzkj.py                                     | 六轴 D-H 模型蒙特卡洛采样，可视化可达工作空间（需 numpy/matplotlib）

  - 静态力矩.py                                 | 给定姿态下各连杆质心与关节轴，估算静态重力力矩

  - robotic_arm_3d_print_workflow.svg           | 机械臂 3D 打印工作流程示意图（矢量）

  - robotic_arm_3d_print_workflow_tree.svg      | 流程/结构树状示意图（矢量）
