%% arm_host.m
% 六轴机械臂 MATLAB 上位机
% 通过 TCP Socket 与 arm_controller (ROS2 Gazebo 仿真) 或 STM32 真机通信
%
% 文本协议（仿真与真机统一）:
%   auto X Y Z              — 笛卡尔移动 (米)
%   shape square cx cy z size — 方形
%   shape circle cx cy z r    — 圆形
%   shape polygon cx cy z r sides — 正多边形
%   shape rect cx cy z w h    — 矩形
%   zero                      — 复位
%   stop                      — 急停
%   pos                       — 查询位姿
%   status                    — 查询状态
%
% 用法:
%   >> arm_host                    % 连接 localhost:9000
%   >> arm_host('192.168.1.100')  % 连接指定 IP
%   >> arm_host('192.168.1.100', 9000)

function arm_host(host, port)
    if nargin < 1, host = 'localhost'; end
    if nargin < 2, port = 9000; end

    fprintf('连接 arm_controller %s:%d ...\n', host, port);

    try
        t = tcpclient(host, port, 'Timeout', 5);
    catch ME
        fprintf('连接失败: %s\n', ME.message);
        return;
    end

    fprintf('已连接。输入 help 查看命令。\n');

    cleanup = onCleanup(@() clear('t'));

    while true
        cmd = input('arm> ', 's');
        if isempty(cmd)
            continue;
        end

        parts = strsplit(strtrim(cmd));
        action = lower(parts{1});

        switch action
            case 'quit'
                break;
            case 'help'
                print_help();
                continue;
            case 'shape'
                if length(parts) > 1
                    cmd = assemble_shape(parts);
                end
            otherwise
                % pass through
        end

        % send command
        writeline(t, cmd);

        % read response(s)
        read_responses(t);
    end

    fprintf('已退出。\n');
end

function read_responses(t)
    % Read lines until we get an ok / error / pos / status response,
    % or a done notification.
    tic;
    while toc < 30  % 30s timeout
        if t.NumBytesAvailable == 0
            pause(0.05);
            continue;
        end
        line = strtrim(readline(t));
        fprintf('  %s\n', line);

        if startsWith(line, 'ok ') || startsWith(line, 'error ') ...
           || startsWith(line, 'pos ') || startsWith(line, 'status ')
            return;
        end
        % done messages: keep reading in case more follow
    end
end

function cmd = assemble_shape(parts)
    % Convert compact form to protocol format:
    %   shape circle cx=0 z=0.2 r=0.03 → shape circle cx 0 z 0.2 r 0.03
    cmd = sprintf('shape %s', parts{2});
    for i = 3:length(parts)
        arg = parts{i};
        if contains(arg, '=')
            kv = strsplit(arg, '=');
            cmd = sprintf('%s %s %s', cmd, kv{1}, kv{2});
        else
            cmd = sprintf('%s %s', cmd, arg);
        end
    end
end

function print_help()
    fprintf(['\n', ...
    '══════════════════════════════════════════════════\n', ...
    '  六轴机械臂 MATLAB 上位机\n', ...
    '══════════════════════════════════════════════════\n', ...
    '  auto X Y Z            — 笛卡尔直线移动 (米)\n', ...
    '  zero                  — 复位到零位构型\n', ...
    '  stop                  — 急停\n', ...
    '  shape square   cx=0 cy=0 z=0.2 size=0.05\n', ...
    '  shape circle   cx=0 cy=0 z=0.2 r=0.03\n', ...
    '  shape polygon  cx=0 cy=0 z=0.2 r=0.03 sides=6\n', ...
    '  shape rect     cx=0 cy=0 z=0.2 w=0.08 h=0.04\n', ...
    '  move_j J1 J2 J3 J4 J5 J6  — 关节空间 (弧度)\n', ...
    '  pos                   — 查询当前位姿\n', ...
    '  status                — 查询系统状态\n', ...
    '  quit                  — 退出\n', ...
    '══════════════════════════════════════════════════\n', ...
    '\n']);
end
