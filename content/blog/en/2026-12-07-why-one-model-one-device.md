---
title: "Why One Model, One Device, One Codebase: Making Inference Optimization O(1)"
date: 2026-12-07
author: InferGround Team
tags: [Architecture, Rust, Systems, Roofline]
slug: why-one-model-one-device
translation: why-one-model-one-device
summary: "Why InferGround rejects shared cross-hardware abstractions, isolates every model × device pair to achieve O(1) optimization complexity, and measures progress by distance to the physical limit."
featured: true
---

How many bytes a chip can read and write per second, how many multiply-adds it can execute, and how much data it can exchange with its neighbours are fixed physical quantities. Together, they dictate how fast a model can produce tokens on a machine.

**InferGround's mission is to explore the physical limits of inference.** To pursue that mission without grinding to a halt as models and accelerators multiply, we made an intentionally unconventional architectural choice: **every model version on every device is its own codebase.**

## The O(N) wall in general inference frameworks

Most inference frameworks are designed to serve dozens of model architectures across multiple hardware backends from a single shared codebase. That generality is valuable for broad coverage, but it carries a hidden scaling tax when you chase the last 20% of hardware efficiency:

- One kernel, memory layout, or scheduling heuristic often serves $N$ different `(model, hardware)` combinations.
- Every deep optimization must prove it does not regress any of the other $N - 1$ combinations.
- Regression suites, feature flags, and lowest-common-denominator abstractions grow with the project.

In practice, the engineering cost of every low-level optimization scales as $O(N)$. Over time, teams stop landing aggressive hardware-specific changes because the blast radius is too large.

## Compile-time coupling, O(1) optimization

InferGround inverts this trade-off:

1. **Coupled at build time, not at run time.** You choose one model and one hardware profile when compiling (`./build.sh --model glm53 --hw b200x8`). One build emits a single Rust + CUDA binary with the official serving configuration compiled in—no model switching at runtime, no Python interpreter, and no environment-variable soup.
2. **Zero sharing in the device layer.** Every `(model, device)` directory owns its own batching, scheduling, speculative decoding control flow, memory layout, multi-GPU collectives, and kernels.
3. **Minimal shared serving layer.** Only strictly device-independent code lives in `crates/`: OpenAI and Anthropic HTTP protocols, tokenization, chat templates, structured-output constraints, tool-call and reasoning parsing, cross-request 3-tier KV cache framing, and worker process supervision.

Because an optimization inside `models/<model>/<device>/` cannot break any other combination, its regression scope stays **O(1)** regardless of how many models or accelerators InferGround supports.

> [!NOTE]
> **We accept the code-duplication trade-off explicitly.** The same optimization idea may be written separately in two model directories. When your goal is approaching the physical ceiling of silicon, paying for extra lines of isolated code is far cheaper than paying an $O(N)$ coordination tax on every kernel change.

## Two distances on every benchmark

When we publish a throughput number on 8× NVIDIA B200, we anchor it with two physical yardsticks rather than marketing ratios alone:

| Yardstick | What it represents | Why it matters |
|---|---|---|
| **Attainable bound** | Measured throughput plus every concrete, scheduled optimization item (each with evidence, range, confidence, and de-duplicated overlaps) | Tells us how close the current build is to exhausting every known idea |
| **Theoretical bound** | Ideal roofline ceiling imposed solely by chip compute, HBM bandwidth, interconnect, and power—assuming perfect scheduling and zero overhead | Measures the unknown frontier that no one yet knows how to turn into code |

For example, on `2026.12.14`, **DeepSeek-V4-Pro** sits at **8,494 tok/s**—already **95–99%** of its attainable bound (8,560–8,890 tok/s)—yet still roughly halfway to its **16,700 tok/s** theoretical bound.

## The four walls between attainable and theoretical

Why is every engine on 8× B200—ours and our peers (SGLang, vLLM, TensorRT-LLM, DeepInfer) alike—still far from the theoretical roofline? In our measurements, the gap concentrates in four physical walls:

1. **The 1,000 W power cap.** Under full tensor-core utilization on B200, SM clocks drop from ~1,965 MHz to 1,250–1,500 MHz, and tensor cores and HBM cannot peak simultaneously. Prefill and full-batch decode already ride the power cap, so time saved in one kernel partly converts into slightly lower clocks elsewhere.
2. **Expert-parallel synchronization.** Every MoE layer exchanges activations twice across all 8 GPUs (`EP8`) and blocks on whichever GPU received the heaviest routing load or throttled lowest.
3. **Kernels at real decode shapes.** Decode steps operate on tens to hundreds of rows, not neat benchmark-sized matrices. GEMMs, dispatch/combine exchanges, and small auxiliary kernels become bound by fixed launch latency rather than peak bandwidth or TFLOPs.
4. **Real-world schedules.** Theoretical models assume all requests arrive and finish in lockstep. Real corpora always contain straggler requests with low speculative-draft acceptance, leaving only one or two requests active in the tail.

## Built for any accelerator vendor

Although our first releases target NVIDIA B200, InferGround's two-layer boundary was designed from day one so any data-centre accelerator can plug in using **only the vendor's native software stack**—a runtime, a build-time kernel compiler, a collective communication library, and optional math libraries.

A vendor writes the isolated device directory under `models/<model>/<device>/`, inherits the entire Rust serving layer and `testkit/` black-box verification suite unchanged, and reports results on the exact same "distance to the physical limit" scale.

If you build or operate a data-centre accelerator and want to explore its physical bound with us, open an issue on [InferGround/inferground](https://github.com/InferGround/inferground/issues).
