---
title: "HardwareGround: An Open-Source Operator Contract and Measured Certification Base for LLM Inference"
date: 2026-12-14
author: InferGround Team
tags: [HardwareGround, Hardware, Architecture, Roofline]
slug: hardwareground
translation: hardwareground
custom_html: hardwareground.html
summary: "Accelerate fast, high-performance LLM support on new hardware while minimizing vendor bring-up effort—introducing HardwareGround's thin C99 operator contract, zero-black-box reference backends, and three automated hg-verify certification gates."
featured: true
popular: 5
---

> [!IMPORTANT]
> **Core Mission**: Enable new accelerators to support frontier LLMs rapidly and at peak performance while reducing hardware vendor integration work to the bare minimum.

- **Faster (2–4 week bring-up)**: Compress months of framework patching into a crisp C99 operator contract that extends across mainstream models at low marginal cost.
- **Higher performance (toward the physical limit)**: Define primitives along real fusion boundaries, expose private weight layouts and native quantization, and benchmark against measured on-device rooflines.
- **Minimal vendor effort (zero framework rewrites)**: InferGround owns serving, scheduling, KV pooling, and control flow; hardware vendors focus strictly on a small set of core kernels and collectives.

## 1. Why HardwareGround?

As models enter the trillion-parameter, long-context, and large-scale MoE era, bringing up new accelerators to serve mainstream LLMs at true silicon efficiency hits three recurring walls:

- **Heavy vendor investment and duplicated work**: Mainstream inference frameworks are tightly coupled to Python, PyTorch, and CUDA with deep abstraction layers and rapid model churn. Every new model forces hardware teams to patch frameworks, schedulers, and dozens of fragmented operators.
- **"Running" is far from "fast"**: Even after months spent getting a model to run through compatibility shims, un-fused atomic kernels, mismatched weight layouts, host launch gaps, and unoptimized collectives typically leave utilization stuck at 20%–40% of hardware potential.
- **No clean, reusable integration contract**: Model teams and silicon teams lack an objective, automatically verifiable engineering interface—turning every new model into a bespoke coordination and debugging cycle.

HardwareGround defines a razor-thin, pure C99 ABI seam between InferGround and each hardware backend:

```text
+-----------------------------------------------------------------------------+
|  InferGround (End-to-End Engine · All Hardware-Agnostic Layers Managed)     |
|  OpenAI / Anthropic API · Tokenizer · Grammar Constraints · Continuous      |
|  Batching · Prefix Cache · KV Pool · Speculative Decode & Multi-GPU Control |
+-----------------------------------------------------------------------------+
      ▼  Thin Pure C99 ABI (Zero Python / Zero PyTorch / External Workspace / Explicit Stream)
+-----------------------------------------------------------------------------+
|  HardwareGround (Executable Spec + 3 Automated Gates via hg-verify)         |
|  5 Runtime & Physical Probes + 10 Core Compute/Fused Operator Primitives ·  |
|  Load-Time Weight Repack Hook (hg_weight_repack) · Capability Discovery     |
+-----------------------------------------------------------------------------+
      ▼  Dynamic Loading (dlopen libhg_*.so), Plug-and-Play Zero-Diff
+------------------------+  +------------------------+  +---------------------+
| backends/cpu-ref       |  | backends/b200          |  | backends/<vendor>   |
| Minimal FP32/BF16 ref  |  | 100% open-source SM100 |  | Vendor-native impl  |
| Math spec & golden ref |  | zero prebuilt libs     |  | (closed .so OK)     |
+------------------------+  +------------------------+  +---------------------+
```

## 2. Four Core Design Principles

### 2.1 Single-model, razor-thin pure C99 ABI (zero Python, zero framework)

Specifications are versioned per flagship model (starting with `dsv41f/v1` for **DeepSeek-V4.1-Flash**), distilling all hardware requirements into **5 runtime and physical probes** plus **10 core operator and fused-block groups** (Dense GEMM, MoE Grouped GEMM, Sparse MLA, Sparse Indexer, EP Dispatch/Combine, and 5 memory-bound fused blocks). The interface passes only plain C POD tensor descriptors, an explicit `stream`, and caller-owned `workspace`.

### 2.2 Dual "zero-black-box" reference backends (100% built from source)

- **`cpu-ref` defines semantics**: A GPU-free handwritten reference where every mathematical detail and edge case can be read in 10 minutes.
- **`b200` sets the performance bar**: Compiled 100% from open source on the spot—**zero prebuilt kernel libraries, zero `libtorch`, zero `libpython`, and zero closed-source `cuBLASLt`**, relying solely on the low-level driver and CUDA Runtime to deliver a transparent SM100 reference implementation and measured roofline scorecard.

### 2.3 IP-safe closed-source delivery (NDA-friendly)

Proprietary microarchitectural kernels, custom ISA instructions, and vendor compiler passes remain inside the vendor's private repository. Vendors simply deliver a shared binary `libhg_<vendor>.so` conforming to `hg_abi.h` to run automated certification and plug straight into InferGround.

### 2.4 Respecting heterogeneous layouts and precisions (not tied to NVIDIA conventions)

A **load-time weight repack hook (`hg_weight_repack`)** lets each chip transform standard weights into its own optimal tile/swizzle layout once at load time with zero runtime repacking overhead. **Capability Discovery** allows native `FP4/FP8` or `W4A8/W8A8/INT8/BF16` implementations to be verified fairly under a unified accuracy gate.

### One command for three automated certification gates (`hg-verify`)

Without editing a single line of Rust, vendors run:

```bash
hg-verify --backend libhg_<vendor>.so
```

to receive a full pass/fail report and measured hardware scorecard:

| Gate | Automated Verification | Engineering Value |
|---|---|---|
| **Gate 1 · Numerical Correctness** | Exercises real model Prefill/Decode shapes (no toy matrices) against `cpu-ref`; runs must-fail negative tests (invalid shapes, out-of-bounds, zero workspace); checks 3× **bitwise-identical** output in deterministic mode. | Guarantees 100% semantic alignment and eliminates silent accuracy drift or memory corruption. |
| **Gate 2 · Systems Compliance** | Enforces **zero implicit hot-path allocations**, strictly asynchronous launch (no hidden host sync), **static Graph Capture/Replay**, multi-GPU multi-process concurrency without deadlock, and **zero Python linkage** via `ldd`. | Ensures kernels drop cleanly into an ultra-low-latency production scheduler without hidden stalls. |
| **Gate 3 · Measured Roofline** | **No datasheet inflation**—probes measure real on-machine HBM read bandwidth (`beta_peak`), peak matrix compute (`F_peak`), and interconnect bandwidth (`B_comm`), then report per-operator MBU and MFU. | Pinpoints real bottlenecks physically and quantifies the exact gap from Phase 1 bring-up to Phase 2 peak efficiency. |

## 3. How HardwareGround Minimizes Vendor Engineering Effort

1. **Zero upper-stack systems work**: HTTP serving, tokenization, grammar constraints, continuous batching, prefix caching, KV memory pools, long-context management, and speculative decoding control flow all live in InferGround. Vendors never touch scheduler or serving code.
2. **High cross-model primitive reuse**: Dense GEMM, MoE Grouped GEMM, Attention/MLA, multi-GPU collectives, and Norm/RoPE/Sampling fused blocks are shared across modern architectures. Once the first model is tuned, expanding to the 2nd and 3rd models reuses almost all heavy kernels with minimal incremental cost.
3. **Built-in spec, answer key, and test rig**: `cpu-ref` removes paper-ambiguity guesswork, pure-source `b200` demonstrates concrete fusion boundaries, and `hg-verify` eliminates custom verification harness work—focusing scarce kernel experts strictly on the top 2–3 bottlenecks.

> [!NOTE]
> **Extra value for model teams and infrastructure operators**: HardwareGround provides an honest, apples-to-apples cross-accelerator yardstick under identical model geometry, real shapes, and measured rooflines. Two-way validation between HardwareGround and InferGround ensures that **passing operator certification directly translates to production-ready end-to-end serving**.

## 4. Four-Step Bring-Up Path

| Step | Timeline | Scope & Deliverable |
|---|---|---|
| **Step 1 · Fetch Spec & Template** | Week 1 | Pull HardwareGround, run `cpu-ref` and the blank `template-vendor` locally, and get familiar with the C ABI and `hg-verify` in 30 minutes. |
| **Step 2 · Phase 0 Hardware Probing** | Weeks 1–2 | Implement the 5 runtime and bandwidth/interconnect probes to generate the chip's **measured roofline upper-bound report** for the target model. |
| **Step 3 · Phase 1 End-to-End Bring-Up** | Weeks 2–4 | Implement the 10 core C ABI operator groups (wrapping existing math libraries first), pass Gate 1 + Gate 2, and serve the full model in InferGround. |
| **Step 4 · Push to the Physical Limit** | Ongoing | Use Gate 3 hotspot scorecards to optimize the top 2–3 bottlenecks, publish verified benchmarks, and reuse primitives to support more flagship models. |

## 5. Open Collaboration & Ecosystem Vision

> How many bytes a chip can read and write per second, how many multiply-adds it can execute, and how much data it can exchange with its neighbours are objective physical quantities; saturating the real potential of every piece of hardware is the mission of foundational systems software.

We invite domestic and international AI chipmakers, compiler teams, and open-source systems engineers to join **HardwareGround** (Apache-2.0):

- Validate your hardware's true measured roofline on flagship models starting from `template-vendor`;
- Co-evolve open operator contracts for next-generation MoE, sparse attention, low-bit quantization, and supernode interconnects;
- Bring every strong new accelerator into the top tier of LLM inference **with minimal effort, at maximum speed, and near its physical limit**.

Main repository: [InferGround/inferground](https://github.com/InferGround/inferground) · Hardware collaboration & test access: `bd@inferground.org`.
