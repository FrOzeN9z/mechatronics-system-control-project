"""
机械臂作为 FDM 打印「运动学执行端」的共享库。

- ``arm_motion.planning``：路径段、工艺占位（与切片/G-code 对接的数据结构）
- ``arm_motion.io``：与 ``robot/`` 固件 USART 文本协议对齐的串口客户端
- ``arm_motion.pipeline``：G-code → 末端轨迹 → 下发（占位，供 print_host 后续接入）

挤出与加热若仍由 Marlin 等第二路串口承担，由上位机在同一流程里编排，不属于本包替代范围。
"""

__version__ = "0.1.0"
