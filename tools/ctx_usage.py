#!/usr/bin/env python3
"""ctx_usage.py — 报告定时任务所在会话的上下文占用（每轮开始先跑一次）。

读该会话的模型请求日志，取最近一次请求的 inputTokens（cacheRead 已包含在内，不重复相加）。
用法：python3 -I tools/ctx_usage.py [窗口大小，默认 500000] [会话 id，默认为本定时任务所在会话]
退出码：0 = 低于 80%；1 = 已达 80%，本轮改为「落盘轮」（小步工作，每步完成立即写台账；空等不会触发压缩）。
"""
import glob
import json
import os
import sys

WIN = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 500000
SESS = sys.argv[2] if len(sys.argv) > 2 else 'ada94208-18f5-4b11-bc83-4f0b67a7758c'
path = os.path.expanduser(f'~/.zcode/cli/rollout/model-io-sess_{SESS}.jsonl')
if not os.path.exists(path):                                   # 会话 id 变了：退回到最新修改的日志
    files = sorted(glob.glob(os.path.expanduser('~/.zcode/cli/rollout/model-io-sess_*.jsonl')), key=os.path.getmtime)
    if not files:
        print('ctx_usage：找不到请求日志，按正常轮处理')
        sys.exit(0)
    path = files[-1]
last = None
with open(path, encoding='utf-8', errors='replace') as fh:
    for line in fh:
        if '"usage"' not in line:
            continue
        try:
            u = json.loads(line).get('response', {}).get('usage') or {}
        except ValueError:
            continue
        if u.get('inputTokens'):
            last = u
if not last:
    print('ctx_usage：日志里还没有用量记录，按正常轮处理')
    sys.exit(0)
tok = last['inputTokens']
pct = tok * 100 / WIN
print(f'上下文 {tok:,} / {WIN:,} tokens = {pct:.1f}%  →  ' + ('已达 80%：本轮做落盘轮（小步 + 即时写台账）' if pct >= 80 else '低于 80%：正常推进'))
sys.exit(1 if pct >= 80 else 0)
