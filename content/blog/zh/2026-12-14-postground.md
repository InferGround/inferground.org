---
title: "PostGround：探索大模型全流程后训练的物理极限"
date: 2026-12-14
author: InferGround 团队
tags: [PostGround, 后训练, 强化学习, 架构设计]
slug: postground
translation: postground
custom_html: postground.html
summary: "用单个 Rust 原生二进制打通大模型全参数后训练全流程：SFT → 偏好优化 → 奖励模型 → 强化学习（含多轮 Agent RL）→ 在线蒸馏。首版面向 Qwen4-35B-A3B × 8×NVIDIA B200，实现训推同进程零拷贝显存权重共享。"
featured: true
---
