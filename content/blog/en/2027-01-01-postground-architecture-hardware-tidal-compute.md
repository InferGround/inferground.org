---
title: "PostGround Technical Deep Dive: Extreme Post-Training Architecture, Multi-Hardware Portability, and Tidal Compute Synergy"
date: 2027-01-01
order: 1
author: InferGround Team
tags: [PostGround, Post-Training, Architecture, Tidal Scheduling, HardwareGround]
slug: postground-architecture-hardware-tidal-compute
translation: postground-architecture-hardware-tidal-compute
summary: "Grounded in real silicon measurements and production deliveries across NVIDIA 8×B200 (Qwen4-35B-A3B), MetaX 8×C500 (Qwen3.5-9B), and T-Head 8×ZW-M890P (Qwen3.5-35B-A3B, 7.2 MB pure-Rust zero-Python ELF), this deep dive unpacks PostGround's five architectural contracts, its 3×+ speedup over stitched open-source RL stacks, rapid non-NVIDIA enablement, Tidal-PostGround synergy with InferGround (lifting 100-node 8×B200 utilization from ~48% to ~86%–90%), and cross-cluster heterogeneous silicon federation."
featured: true
---

> **Overview**: As frontier LLM progress shifts from brute-force thousand-GPU pre-training toward high-signal post-training, reinforcement learning (RL), and long-horizon agent iteration, the open-source ecosystem is still stitching together two giant Python stacks with Ray and shuffling hundred-gigabyte weight shards over NCCL—all tightly coupled to NVIDIA's proprietary third-party libraries. The result: expensive accelerators routinely plunge below 5%–15% MFU in post-training, bringing up a new model architecture or non-NVIDIA accelerator takes months to over a year, and hundred-million-dollar online inference fleets sit idle at 25%–35% utilization every night.
>
> **[PostGround](/blog/postground/)** is the InferGround team's native systems engine built specifically for end-to-end LLM post-training. Anchored in real silicon measurements and production deliveries across **NVIDIA 8×B200**, **MetaX 8×C500 (MACA)**, and **T-Head 8×ZW-M890P (PPU/SAIL)**, this article systematically examines five core themes: chasing physical limits, how PostGround diverges fundamentally from mainstream open-source frameworks, rapid non-NVIDIA hardware enablement, the **Tidal-PostGround** compute synergy built alongside InferGround, and evolving toward **cross-cluster heterogeneous accelerator federation**.

---

## Executive Summary

| Core Dimension | PostGround's Systems Answer | Silicon Evidence & Quantitative Anchors |
|---|---|---|
| **1. Chasing Physical Limits** | Follows **"One Model × One Device × One Codebase"**, eliminating general-purpose autograd and cross-stack abstraction taxes. One native binary unifies `SFT → DPO / Preference → RM → GRPO / Agent RL → Online Distillation (OPD) + joint MTP`, tracked against hardware ledgers and dual-track scientific gates | `8×B200` `Qwen4-35B-A3B` full-param DPO **`3.80×`** ms-swift, full-param SFT+MTP **`3.46×`** ms-swift; `8×C500` `Qwen3.5-9B` full-param SFT **`53.04%–55.63% MFU`**, `mcGraph` rollout **`132.5×`** speedup; `8×M890P` `Qwen3.5-35B-A3B` pure-Rust SFT **`3.07×`** PyTorch FSDP2, rollout **`3.18×`** SGLang |
| **2. Paradigm Break vs. Competitors** | Rejects the `O(N)` stitched paradigm ("PyTorch/Megatron trainer + vLLM/SGLang inference + Ray glue") for an `O(1)` compile-time specialized single-process architecture: zero-copy in-place shared weights (`C-W`), mathematically lossless packing & unified Two-Pass Chunked LCE (`C-D`), and native TITO / Partial Rollout (`C-R`) | Eliminates `transformers`/`vLLM`/`SGLang` dependency hell, 100 GB weight reshard copies, and Python launch bubbles; ships a **`7.2 MB` pure-Rust zero-Python/zero-PyTorch ELF** on `8×M890P` while preserving native FP32 tensors and `mtp.*` speculative heads |
| **3. Non-NVIDIA Enablement** | **"If it has compute, it can run post-training"**: 80% pure-Rust common core reused untouched + ultra-thin pure-C ABI vendor layer + **[HardwareGround](/blog/hardwareground/)** operator contracts + AI-assisted kernel harvesting/generation + `CPU FP64 twin / 0-GPU CI`, tailored to each chip's physical topology | No 12–24 month wait for a full PyTorch/Megatron/Ray/vLLM ecosystem port; verified end-to-end on both **MetaX C500** and **T-Head M890P** in real hotel voice-outbound V5.2 production delivery (`34.66B` full-param SFT in just **`22.72 min`**—**`2.25×`** faster than C500 PyTorch `80M` LoRA with strict red-line pass rate reaching **`14/16 = 87.50%`**) |
| **4. Tidal Synergy with InferGround** | Pairs with **InferGround** as a "spatial compression + temporal valley-filling" dual engine: InferGround compresses daytime inference to physical limits to reclaim whole nodes statically, while a node-level `/metrics`-driven tidal scheduler shifts overnight nodes losslessly to **Tidal-PostGround** | Continuing [Breaking the Diurnal Compute Bottleneck](/blog/tidal-compute-inferground-postground/): on a 100-node `8×B200` data center with zero new hardware CapEx and zero daytime SLA loss, 24h aggregate utilization jumps from **`~48%` to `~86%–90%`**, unlocking an equivalent **`~45–50` 8×B200 nodes (360–400 GPUs)** of 24×7 post-training capacity—with even greater compounding gains on domestic large-HBM centers like M890P |
| **5. Cross-Cluster Heterogeneous Federation** | **Autonomous within clusters, zero collectives between clusters**: mixed silicon fleets (e.g., `B200` + `M890P` + `C500`) each run their own native binary and native collectives, exchanging only hardware-agnostic **TITO+R3 traces / Canonical `ΔW` / DiLoCo pseudo-gradients** | Prioritizes **flagship Anchor Learners + multi-vendor / off-peak heterogeneous Remote Rollout / Teacher / RM workers**, absorbing cross-chip numeric drift via **TIS/MIS + forced R3 replay + KL admission gates** and eliminating fast/slow stragglers via Pull work-stealing—weaving mixed legacy silicon islands into one post-training network |

---

## 1. First Principles: Chasing the Physical Limits of a Specific Model on a Specific Device

### 1.1 Why Post-Training Must Be Rewritten from First Principles

For the past several years, the industry treated post-training as an afterthought—repurposing pre-training frameworks (Megatron-LM / FSDP2) for SFT and gluing an online serving engine (vLLM / SGLang) alongside it via Ray to assemble an RL pipeline. Against the 2025–2026 generation of frontier architectures, that stitched model has hit a hard wall:

1. **Rapidly diversifying hybrid architectures**: Flagship sparse-hybrid models like `Qwen4-35B-A3B` and `Qwen3.5-35B-A3B` combine **linear attention (GDN / Gated DeltaNet) + periodic sparse/full attention (QSA / GQA) + 256 fine-grained MoE experts + 4-way Hyper-Connections + a 20.5B n-gram PLE embedding table + MTP speculative heads** inside a single network. General-purpose frameworks trying to support hundreds of legacy architectures either drown hot paths in Python branches and fragmented tiny kernels, or simply drop MTP and freeze PLE and the QSA indexer—breaking semantic parity with the serving stack.
2. **Post-training is a deeply heterogeneous workflow**: A real flagship or domain post-training cycle chains **SFT (dense fwd/bwd) → DPO / preference optimization (paired reference scoring + policy update) → Reward Modeling (scalar head + high-frequency scoring) → online RL via GRPO/DAPO & multi-turn Agent RL (massive autoregressive rollouts + tool sandboxes + policy gradients) → Online Policy Distillation (OPD teacher logprob distillation)**. In RL and Agent RL, **70%–90% of wall-clock time is spent in rollout rather than backprop**, yet mainstream stacks burn vast compute repeatedly switching modes, resharding weights, and cold-starting separate engines.
3. **Abstraction layers waste physical silicon headroom**: Dynamic autograd graphs, general dynamic memory allocators (frequent `malloc/free` and HBM fragmentation), and opaque black-box libraries leave massive bandwidth and FLOPs stranded. On an 8-card server whose hardware can comfortably sustain full-parameter post-training and high-concurrency rollouts, general stacks either OOM into LoRA or collapse to single-digit MFU under sync stalls and host launch bubbles.

**PostGround's design goal is singular and uncompromising: abandon the illusion of one generic codebase for every model and chip, and instead build a compile-time-locked, single-process native engine for one specific model on one specific device—approaching the physical ceiling of every machine with zero redundancy and zero abstraction tax.**

### 1.2 Two Physical Yardsticks and the `O(1)` Philosophy of “One Model × One Device × One Codebase”

Consistent with the entire InferGround family (see [Why One Model, One Device, One Codebase](/blog/why-one-model-one-device/)), PostGround replaces heuristic tuning with **physical accounting and mathematical contracts**:

- **Collapsing complexity from `O(N)` to `O(1)`**: Every new model (`M`) or accelerator (`D`) in a generic framework causes the test and optimization matrix to explode as `O(M × D)`, where any fused kernel change risks regressing dozens of unrelated models. PostGround enforces strict directory isolation (`models/<model>/<device>/`): each target serves **exactly one architecture** on **exactly one hardware topology**—dimensions, head counts, expert counts, vocabulary size (e.g., `V = 248,320`), sharding layout, and on-chip SRAM are all compile-time constants, keeping optimization scope strictly `O(1)`.
- **Two hard physical yardsticks**: PostGround never treats "20% faster than a slow baseline" as done. Every stage maintains a full **Hardware Ledger** tracking MFU, HBM bandwidth utilization, interconnect time (NVLink / ICN2 / MXLink), and a mandatory three-metric watchdog (Client CPU / System CPU / Accelerator Utilization), measured against two bounds:
  - **Theoretical Upper Bound**: the unbreakable roofline set by datasheet peak FLOPS, HBM bandwidth, and interconnect bandwidth;
  - **Reachable Upper Bound**: the realistic ceiling under target sequence length, actual expert load balance, and interconnect topology after irreducible compute/communication dependencies.
- **Full-pipeline single-binary coverage**: Full-parameter `SFT`, `DPO / IPO / SimPO / ORPO`, `Bradley-Terry RM`, `GRPO / DAPO / Dr.GRPO / GSPO / CISPO / RLOO / REINFORCE++`, multi-turn `Agent RL`, `Online Policy Distillation (OPD)`, and joint `MTP` training—alongside bitwise-deterministic resume and lossless HuggingFace `safetensors` export—all live inside one native binary with zero external inference engine.

### 1.3 Five Core Architectural Innovations (The Five Physical-Limit Contracts)

To saturate both training and rollout simultaneously on a single 8-card node, PostGround locks down five interlocking architectural contracts:

![PostGround Single-Process Zero-Copy Architecture and Five Contracts](/assets/diagrams/postground-arch-contracts-en.svg)

1. **Contract `C-W`: In-Process, Zero-Copy, In-Place Shared Weights**
   - Both the trainer and the built-in rollout engine (inheriting InferGround's kernel design) execute inside the same process on the same accelerators using an **identical weight-sharding layout** (e.g., `EP8 + DP8 ZeRO-1` for MoE, `DP8 + ZeRO-1` for dense models).
   - Optimizer steps update weights **in-place**, so device weight pointers never move after startup. After every RL policy update, rollout incurs **zero weight copies, zero resharding, and zero IPC serialization**—and captured `CUDA Graph` / `mcGraph` instances replay across weight versions without recapture.
   - Training activations/gradients and rollout KV Cache / GDN state pools **mutually exclusively reuse** the same static HBM Arena across phases, eliminating dynamic fragmentation and `OOM-retry` stalls.

2. **Pure-Rust Host Orchestration + Hardware-Specific Fused Kernels**
   - Removes the Python runtime, dynamic autograd dispatch, hot-path `malloc/free`, and synchronous host copies.
   - On **T-Head M890P**, a stream-ordered caching allocator and fused kernels eliminated roughly **1,500 `cudaMalloc/Free` calls and 62 implicit stream syncs per step**, shrinking decode D2H transfers from `63.5 MB` to `512 B`, while two-stage deterministic parallel reduction cut `bwd_gdn` from `1,336 ms` to `260.5 ms` (**`5.13×`** speedup).
   - On **MetaX C500**, a custom Wave64 2D register-shift zero-scratch `Conv1d` fused kernel accelerated the op by **`12.90×`** (`44.26 ms → 3.431 ms`) and saved `512 MiB` HBM, while a BF16 direct-write embedding backward kernel saved **`4.07 GiB`** peak VRAM per step with **0-bit deterministic equivalence**.

3. **Contract `C-D`: Mathematically Lossless Packing & Unified Two-Pass Chunked LCE**
   - Variable-length post-training samples waste >60% compute if padded, yet naive packing leaks cross-sample state and silently degrades model quality. PostGround explicitly isolates every stateful boundary in the data contract—for `Qwen4-35B-A3B`, all **6 stateful boundaries** (GDN `conv1d` causal convolution, GDN recurrent state, QSA sparse block selection, n-gram PLE context, PLE dilated convolution, and mRoPE `position_ids`).
   - All loss normalizers (per-sample, per-token, per-pair, per-group) are folded upstream into per-token `loss_weight`, guaranteeing **strictly invariant mathematical gradients** across arbitrary micro-batch splits or elastic multi-node scaling.
   - For ultra-large vocabularies (`V = 248,320`), a **Unified Two-Pass Chunked Linear Cross-Entropy (LCE)** head never materializes `[T, 248320]` FP32 logits in HBM and serves SFT, DPO, RL, and OPD through a single shared graph.
   - Multi-turn chat masks are generated in Rust via incremental template rendering, eliminating brittle literal substring-matching label bugs common in open-source stacks (e.g., `slime#2764`-class bugs).

4. **Contract `C-R`: Native TITO (Token-In / Token-Out) Multi-Turn Agent RL & Host-RAM Dual-Weight Hot Swap**
   - A built-in OpenAI-compatible session server tracks exact **Token ID sequences, per-token `behavior_logp`, weight version IDs, and MoE R3 routing indices** across multi-turn tool calls and code sandboxes—never passing through a lossy "token → text → re-tokenize" loop that corrupts policy gradients.
   - Natively supports **Partial Rollout** (resumable long trajectories) and **1-step async (`Δv ≤ 1` + TIS/MIS importance-sampling correction + R3 routing replay)**.
   - Whenever DPO reference policies, RM scoring, or OPD teacher models require a second set of weights, PostGround avoids spinning up a separate inference cluster and instead executes a **pinned Host-RAM full-duplex `D2H || H2D` hot swap** inside the same node (measured on C500 at **`0.491 s`** for `36.79 GB` bidirectional transfer—**`74.86 GB/s`**—with **0-bit exact policy weight restoration**).

5. **Dual-Track Scientific Verification Gates & Lossless Format Fidelity**
   - Strictly separates **deterministic gates** (CPU FP64 twin rel-L2 `< 1e-12`, finite-difference gradient checks, 2-run single-step bitwise determinism, bitwise checkpoint resume, SHA-256 byte-exact HF export round-trip) from **chaotic gates** (long-horizon multi-step training against multi-seed statistical bands). Every numerical discrepancy demands constructive proof.
   - **Lossless native format fidelity**: Preserves every native FP32 sensitive parameter (`A_log` / `dt_bias`—e.g., `48/48` on `Qwen3.5-9B`, `60/60` on `Qwen3.5-35B-A3B`) alongside jointly trained `mtp.*` speculative heads. Standard PyTorch+PEFT/Transformers pipelines frequently downcast native FP32 weights to BF16 and silently strip `mtp.*`, breaking speculative decoding upon deployment.

---

## 2. Architectural Paradigm Comparison: PostGround vs. Mainstream Open-Source Post-Training Frameworks

By 2026, over a dozen open-source post-training and RL stacks have emerged—including `ms-swift`, `TRL`, `torchtitan`, `NeMo Automodel`, `NeMo-RL`, `verl`, `miles`, `SkyRL`, `slime`, and `Megatron-LM`. Following the release of `Qwen4-35B-A3B` (56.8B total parameters including the 20.5B PLE table), we conducted a line-by-line source audit across these repositories (`P0-7` matrix). The conclusion is stark: **the gap between PostGround and stitched open-source frameworks is not incremental tuning—it is a generational shift in systems paradigm.**

### 2.1 Five Structural Design Differences

| Dimension | Stitched Open-Source Stacks (`verl` / `ms-swift` / `NeMo-RL` / `miles` / `SkyRL` / `TRL`, etc.) | PostGround Native Specialized Architecture |
|---|---|---|
| **1. Process & Runtime Model** | **Dual-stack multi-process glue**: Trainer (PyTorch / Megatron / FSDP2) + Serving engine (vLLM / SGLang) + Ray orchestrator shuffling weights over NCCL/IPC; prone to fatal Python dependency conflicts (e.g., `transformers ≥ 5.26` vs `vLLM < 5.26` vs `SGLang == 5.19` on Qwen4) | **Single-process native binary**: zero Ray, zero cross-stack dependency conflicts; M890P ships a **`7.2 MB` 100% pure-Rust zero-Python / zero-PyTorch ELF** with built-in isomorphic rollout and zero-copy in-place weights (`C-W`) |
| **2. Abstraction & Evolution Cost** | **`O(N)` lowest-common-denominator abstraction**: one stack stretched over 100+ models and 10+ parallelism combinations; when hybrid architectures (GDN + QSA + HC + 20.5B PLE) arrive, upstream branches are missing, stuck in PRs, or freeze PLE / drop MTP | **`O(1)` model × device compilation**: explicit forward/backward graphs, compile-time tensor shapes, and static HBM Arenas remove autograd dispatch tax and memory fragmentation with zero cross-model regressions |
| **3. Memory & Weight-Sync Tax** | Colocate mode repeatedly runs `sleep`/`offload` plus per-parameter `full_tensor()` / `bridge.export_weights`; failing to skip a 41 GB PLE table stalls sync for tens of seconds, or FSDP2 full-table All-Gather blows past 196 GB into OOM | **0-copy, 0-reshard** in-place weight sharing; static mutual exclusion between train activations and rollout KV; second-weight ref/RM/teacher handled via pinned full-duplex Host-RAM DMA (`0.49s` class) inside a single 8-card node |
| **4. End-to-End Pipeline Parity** | **Fragmented stages**: `torchtitan` / `NeMo Automodel` lack DPO/RM/OPD; `verl` / `miles` / `SkyRL` focus on RL without BT-RM or complete DPO; most drop `mtp.*` and downcast native FP32 tensors to BF16 in HF export | **One stack across the entire lifecycle**: SFT, DPO variants, RM, GRPO family, multi-turn Agent RL, OPD, and joint MTP share one forward pass and Two-Pass LCE head; native TITO removes re-tokenization drift with 100% lossless export |
| **5. Non-NVIDIA Portability Cost** | **Ecosystem lock-in trap**: tightly coupled to PyTorch + Megatron-Core + TransformerEngine + FlashAttention + vLLM/SGLang + Ray + NCCL; missing any single link breaks RL, stretching new-chip bring-up to 12–24 months | **Hardware-first + ultra-thin vendor binding**: 80% pure-Rust core reuses untouched; needs only native device driver, basic collectives/GEMM, and harvested/AI-generated fused kernels—reaching 3× competitor throughput in weeks |

### 2.2 Cross-Platform Silicon Benchmarks: Empirical Proof Across Three Architectures

Architecture claims only count when backed by hardware measurements. Below is PostGround's head-to-head accounting across **NVIDIA 8×B200**, **MetaX 8×C500**, and **T-Head 8×ZW-M890P** against same-node mainstream open-source baselines (all guarded by full hardware watchdogs and lossless verification gates):

![PostGround Three-Platform Silicon Benchmarks: Speedups vs Open Frameworks and Full-Param SFT vs PyTorch LoRA](/assets/diagrams/postground-benchmarks-en.svg)

| Platform, Model & Track | PostGround Measured Performance | Same-Node Open-Source Baseline | Speedup & Key Engineering Proof |
|---|---|---|---|
| **8× NVIDIA B200 · `Qwen4-35B-A3B`** (56.8B total, EP8+DP8) · **Full-Param SFT + MTP** | **`104,006`** non-pad tok/s (`19.17 s/step`, `14.6% MFU`, w/ MTP) | `ms-swift` (w/ MTP): `30,100 tok/s` (`4.2% MFU`); `torchtitan` (**no MTP**): `107,105 tok/s` (`12.8% MFU`) | **`3.46×`** faster than `ms-swift`; with MTP (~9% cost) already reaches `0.971×` no-MTP `torchtitan` (with `>1.5 s/step` P8 headroom mapped); all 5 correctness gates passed (bitwise resume + 54/54 byte-exact HF export) |
| **8× NVIDIA B200 · `Qwen4-35B-A3B`** · **Full-Param DPO & RM** | DPO **`26.47 pair/s`** (`14.1% MFU`, multi-epoch amortized **`35.1 pair/s`**); RM val acc **`0.7833`** | `ms-swift` DPO: `6.97 pair/s` (`3.7% MFU`); `ms-swift` RM 3-seed band: `0.7828–0.7865` | **`3.80×`** faster full-param DPO vs `ms-swift` (`5.04×` amortized); RM accuracy sits squarely inside the 3-seed reference band, with offline vs HTTP scoring bitwise identical across 11,520 examples |
| **8× MetaX C500 · `Qwen3.5-9B`** (9.20B Dense, DP8+ZeRO-1) · **Full-Param SFT / Rollout / V5.2 Production** | Pure SFT **`17,530.6 tok/s`** (**`53.04% MFU`**, `less:8` hits `53.55%`); `8×DP1 mcGraph` rollout **`23,042.4 tok/s`**; V5.2 **9.20B full-param SFT `29.42 min`**, strict red-line **`12/16 (75.0%)`** (PG LoRA `24.39 min` / **`13/16`**) | Standard `PyTorch+PEFT` **80M LoRA**: V5.2 takes **`51.18 min`**, strict red-line `11/16 (68.75%)`, downcasts `48/48` native FP32 to BF16 and drops `mtp.*` | **Training `115×` more parameters in full-param SFT runs `1.74×` faster than PyTorch LoRA**, with higher quality and lossless `48/48` FP32 + `mtp.*` retention; `mcGraph` rollout surges **`132.5×`** (0-bit exact); Host-RAM bidirectional swap takes `0.49s` (`74.86 GB/s`) |
| **8× T-Head ZW-M890P · `Qwen3.5-35B-A3B`** (35.95B MoE, 100% pure-Rust `7.2 MB` ELF) · **Full-Param SFT / Rollout / V5.2 End-to-End** | SFT `sft4k` **`13,749.9 tok/s`** (`sft2k` `13,152.5`, w/ MTP `11,988.6`); rollout `dec128` **`6,919.2 tok/s`**; V5.2 **34.66B full-param SFT `22.72 min`** + DPO `3.19 min` + online GRPO-R3 `8.87 min`, strict red-line **`14/16 (87.50%)`** | Same-node `PyTorch FSDP2` SFT (no MTP): `4,479.6 tok/s`; same-node `SGLang 1.0` rollout: `2,174.54 tok/s`; cross-platform C500 PyTorch `80M` LoRA: `51.18 min` | Pure-Rust SFT reaches **`2.94×–3.07×`** PyTorch FSDP2 (**`2.68×`** with MTP), rollout hits **`3.18×`** SGLang; **training `432×` more parameters in 34.66B full-param SFT takes just 22.72 min (`2.25×` faster than 9B LoRA)**, setting a new red-line record with 14-shard `71.93 GB` reload 16/16 character-identical |

> **A paradigm-shifting empirical takeaway**: Conventional wisdom claimed that domestic or mid-range accelerators with tighter HBM or compute could only scrape by with LoRA during post-training. PostGround's production deliveries on C500 and M890P shatter that assumption: **once framework dispatch overhead, memory fragmentation, and sync bubbles are stripped away, full-parameter SFT not only crushes LoRA on quality and lossless FP32/MTP preservation—it finishes 1.74× to 2.25× faster in wall-clock time than PyTorch LoRA!**

---

## 3. Breaking CUDA Lock-In: Rapid Non-NVIDIA Enablement — “If It Has Compute, It Can Run Post-Training”

An unwritten dogma has long haunted AI infrastructure: even when domestic or non-NVIDIA accelerators match single-card FLOPS and HBM bandwidth, they can barely serve inference—never serious full-pipeline post-training or RL.

### 3.1 Why Traditional Post-Training Stacks Stall on Non-NVIDIA Silicon

The bottleneck is rarely the silicon itself; it is the **multi-layer, tightly coupled dependency wall** of traditional open-source RL stacks:

![Breaking CUDA Lock-In: Stitched 8-Layer Open-Source RL Chain vs. PostGround Hardware-First Direct Architecture](/assets/diagrams/postground-non-nvidia-porting-en.svg)

If even one link in this chain has a gap—say `cuDNN SDPA` lacks `head_dim=256`, `vLLM` clashes with the trainer's `transformers` version, or the collective library misses an async FSDP2 primitive—the entire RL stack stalls or silently falls back to a 10×–100× slower CPU/eager path.

As we argued in [NVIDIA Has No Moat](/blog/nvidia-has-no-moat/): **CUDA's real moat was never kernel syntax, but the decade-thick wall of proprietary third-party black-box libraries piled on top of it. In the era of AI-assisted systems engineering and native compilation, any accelerator with genuine matrix compute, HBM bandwidth, and a clean base driver/compiler can bypass that bloated wall via standardized operator contracts and run faster than the generic CUDA stack.**

### 3.2 PostGround’s Four-Layer Methodology for Non-NVIDIA Portability

PostGround compresses full-pipeline post-training bring-up on a brand-new non-NVIDIA accelerator from 1–2 years down to **weeks** through four deliberate layers:

1. **80% Pure-Rust Common Core Reused Untouched**
   - The most complex chip-agnostic post-training logic—`postground-rl` (GRPO/DAPO/GSPO/CISPO/TIS/MIS/R3 policy gradients & advantages), `postground-reward` and scoring sidecars, `inferground-hf-tokenizer` (byte-exact tokenization and incremental ChatML masking), `postground-data` (lossless packing and `loss_weight` folding), and `postground-ckpt` (deterministic checkpoints and HF Safetensors round-trips)—is written in **100% pure Rust** and compiles across hardware targets with virtually zero modification.

2. **Ultra-Thin Pure-C ABI Vendor Layer + HardwareGround Operator Contracts**
   - Zero dependency on `PyTorch`, `libtorch`, `Ray`, or `TransformerEngine`. A new target only binds to its leanest native primitives: device memory/stream APIs, base collectives (e.g., MetaX `mccl`, T-Head `pccl`), base GEMM (`mcblasLt`/`cublasLt`), plus compact device-native kernel binaries (`.hgbin` / `.hsaco` / `.cubin`) harvested or generated offline via **[HardwareGround](/blog/hardwareground/)** contracts and SHA-256 pinned in `kernels.toml`.
   - Whenever a vendor black-box library hits a blind spot (such as `libtransformer_engine.so` lacking `hd=256` on M890P and triggering a silent CPU fallback), PostGround's **Fail-Loud zero-overhead dispatch counters** catch it immediately—allowing thin C++ glue to `dlopen` container binaries directly (zero-Python `flash_attn_2_cuda.so`) or compile deterministic fused kernels offline.

3. **Hardware-First Physical Topology Design (Never Bend Silicon to Framework Templates)**
   - Generic stacks force silicon into rigid TP/PP/FSDP templates. During P0–P2 bring-up, PostGround micro-benchmarks every physical boundary first—SM/CU count, warp/wave width, on-chip SRAM, HBM bandwidth, intra-island fabric, and cross-NUMA links—and **derives the optimal parallelism and memory plan backwards from physics** (see [Hardware-First Performance Engineering](/blog/hardware-first-performance-engineering/)).

4. **Dual-Track Offline Verification (`CPU FP64 Twin` + `MOCK=1` + `0-GPU CI` + `P0–P8` Gates)**
   - Before touching a single accelerator, the full forward/backward graph, every loss function, every layer's gradients (`< 1e-6` vs finite differences, `< 1e-12` vs reference), and checkpoint resume are verified against a CPU FP64 twin—clearing >90% of bugs off-device.
   - On hardware, bring-up follows a disciplined `P0 (hardware probes & competitor anchors) → P3 (core fused kernels) → P4 (SFT) → P5 (DPO/RM) → P6/P7 (in-process rollout & online RL) → P8 (roofline tuning)` pipeline, with mandatory three-metric watchdogs (Client CPU / System CPU / Accelerator Util) blocking host-bound false measurements.

### 3.3 Two Real-World Domestic Silicon Breakthroughs

PostGround proves cross-hardware portability in production on two architecturally distinct domestic accelerators—from custom kernels all the way to live exported checkpoints:

#### Case 1: MetaX C500 (MACA / Wave64 / 64 GiB HBM) × `Qwen3.5-9B`

- **Hardware constraints**: `64 GiB` HBM2e per card (~63.2 GiB usable), no native FP8 Tensor Cores, **Wave64 execution** with `64 KiB` smem; 16-card dual-NUMA `8+8` server with `52.9 GB/s` intra-island MXLink but only `4.42 GB/s` cross-NUMA UPI.
- **PostGround hardware-first solution**:
  - **Zero TP, zero cross-NUMA**: Pure BF16 **`DP8 + ZeRO-1`** locked inside a single 8-card NUMA island completely avoids the UPI cliff—while natively unlocking independent **`8×DP1` zero-copy rollouts** (zero inter-GPU comm, zero straggler tail).
  - **Wave64 deterministic fused kernels**: P8 landed a 2D `(C/64, 64)` register-shift zero-scratch `Conv1d` (`12.90×` speedup), Wave64 two-stage zero-atomic deterministic `RMSNorm/Gate` backward and BF16 direct-write embedding backward (saving `4.07 GiB` VRAM/step), reverse-order static bucketed async collectives (`-59.6%` comm calls), and selective recompute (`--recompute less:6`).
  - **Outcome**: Pure SFT reached **`17,530.6 tok/s` (`53.04% MFU`, median `gpu_util` `95.5%`)**; `8×DP1 mcGraph` rollout reached **`23,042.4 tok/s` (`132.51×` speedup, 0-bit exact)**; pinned full-duplex `D2H || H2D` Host-RAM hot swap ran in `0.491 s` (`74.86 GB/s`); `15.73M`-token math SFT on `Qwen3.5-9B-Base` cut validation loss by `23.6%`; and on hotel voice-outbound V5.2, **9.20B full-param SFT finished in 29.42 min—beating PyTorch 80M LoRA (51.18 min) in both speed and quality**.

#### Case 2: T-Head ZW-M890P (PPU/SAIL / 39 Large SMs / 144 GiB HBM) × `Qwen3.5-35B-A3B` MoE

- **Hardware constraints**: `144 GiB` HBM per card (`1,152 GiB` per 8-card node), 39 huge SMs (`256 KiB` smem/SM, severely penalizing fragmented kernels and low-parallelism reductions), two 4-Clique ICN2 islands with 4 inter-group bridges (PCCL measured at `126.3–133 GB/s`).
- **PostGround 100% pure-Rust zero-Python solution**:
  - Shipped a single **`7.2 MB` native Rust ELF binary `qwen35-m890p-v8`** (`ldd`-verified zero `libpython`, zero `libtorch`, zero `torchrun`) running `EP8 + DP8 ZeRO-1`.
  - Harvested 12 upstream FLA GDN kernels offline at 0-GPU cost (including `fwd_h_final` eliminating prefill state truncation for a `7.07×` gain) plus DeepGEMM `k_grouped` 32-expert fused `dW` (`2.65×–2.89×`), called container `flash_attn_2_cuda.so` via zero-Python `dlopen` to solve `hd=256` (`4,500×` faster than CPU fallback), and upgraded `RMSNorm dW` to two-stage sharded reduction tailored to the 39 large SMs (**`5.13×`** speedup on `bwd_gdn`).
  - **Outcome**: Full-param SFT hit **`13,749.9 tok/s` (`3.07×` PyTorch FSDP2)** (`11,988.6 tok/s` / `2.68×` with MTP); rollout reached **`6,919.2 tok/s` (`3.18×` SGLang 1.0)**; on hotel voice-outbound V5.2, 34.66B full-param SFT took just **`22.72 min`** and pushed strict business red-lines to **`14/16 (87.50%)`** (**100% zero errors** across six core scenarios including privacy protection and no-order polite closure), followed by full-param DPO (`3.19 min`) and online GRPO-R3 (`8.87 min`), with 14-shard `71.93 GB` lossless HF export reloading `16/16` character-for-character identical.

> **Bottom line on hardware portability**: Under PostGround's architecture, non-NVIDIA silicon no longer waits years for bloated third-party stacks to catch up. **Any chip with genuine compute, HBM bandwidth, and a working base driver can deliver multi-fold faster full-parameter post-training and RL than generic CUDA stacks within weeks—truly making post-training possible wherever compute exists.**

---

## 4. Deep Synergy with InferGround: Tidal-PostGround for Maximum Fleet Utilization and Data-Center ROI

If single-node roofline engineering solves **"how much work each accelerator performs per second (the spatial dimension)"**, the other half of a data-center operator's P&L lives in the **temporal dimension**—the massive **diurnal traffic waste** dictated by human schedules and business cycles.

Building on our architectural blueprint [Breaking the Diurnal Compute Bottleneck](/blog/tidal-compute-inferground-postground/), **PostGround was never designed as an island—it is the twin engine to InferGround, sharing the same physical-limit philosophy, weight layouts, and operational contracts.** Together, they lift pure-inference data-center utilization from the industry norm of **`~45%–52%`** to **`~86%–90%`**, maximizing both fleet utilization and commercial return.

### 4.1 The Structural Black Hole: Paying for Peak, Idling Through Troughs

Every online inference cluster serving chat, APIs, or coding agents suffers a brutal economic mismatch:

- **Daytime peak (10:00–20:00)**: Concurrency saturates and online headroom is capped around **70%–80%** (rarely above 85%) to protect TTFT/TPOT SLAs and absorb bursts;
- **Overnight trough (00:00–08:00) & weekends**: Traffic drops sharply and real utilization falls to **25%–35%**;
- **Depreciation, liquid cooling, and power burn 24 hours a day**: Weighting 75% daytime, 50% shoulder, and 25% overnight demand yields an effective 24h average of only **`~48%`**—leaving nearly half of top-tier assets spinning idle every night. Deep overnight API discounts run into price wars and demand ceilings, while physically segregating training and inference racks leaves inference idle at night while algorithm teams wait in GPU queues.

### 4.2 Two System Levers + Node-Level Three-Pool Topology

For online serving and post-training to coexist losslessly inside one compute pool, **switching must happen at the whole-node (Node-level) boundary—never fine-grained same-GPU colocation.** Flagship MoE serving and full-parameter post-training are mutually exclusive over HBM capacity, memory bandwidth, and inter-GPU fabric; cramming them onto one GPU guarantees fragmentation and p99 TTFT/TPOT tail-latency collapse.

Around whole-node switching, InferGround and PostGround pull two interlocking levers:

![InferGround + Tidal-PostGround Three-Pool and Cross-Cluster Tidal Synergy Architecture](/assets/diagrams/postground-tidal-synergy-en.svg)

#### Lever 1 (Spatial): InferGround Compresses Daytime Peak to Statically Free an Always-On Anchor Pool

Most tidal-scheduling proposals focus only on overnight troughs while overlooking **the whole nodes wasted during daytime peak by inefficient open-source serving stacks**:

- On **`8× NVIDIA B200`**, shipped [`InferGround v2026.12.28`](/blog/release-2026-12-28/) outperforms mainstream open-source engines by **`1.12×–1.63×`** same-node (`Hy4` `1.63×` vLLM, `Hy4-Flash` `1.52×` vLLM, `GLM-5.3` `1.49×` TRT-LLM, `MiMo-V2.6-Flash` `1.32×` SGLang, `GLM-5.3-Flash` `1.24×` vLLM, `DeepSeek-V4-Pro` `1.18×` SGLang, `DeepSeek-V4.1-Flash` `1.12×` DeepInfer; plus strong leads on 256-concurrency long multi-turn agents with 36× tokenize caching and overlapped grammar masking).
- On **`8× T-Head M890P`**, InferGround's node-level efficiency gain is even larger: **`1.28×` (GLM-5.3) to `3.37×` (DeepSeek-V4.1-Flash)** over same-node SGLang under official coupled benchmarking, expanding under node-level PD disaggregation (`8P+8D`) to **`1.73×–2.17×` (GLM-5.3) and `4.44×–4.78×` (DeepSeek-V4.1-Flash)** over the best competing PD setup!
- **Compounding multiplier**: On a 100-node `8×B200` data center, even a conservative **`1.35×`** high-load serving gain cuts daytime peak fleet demand from `100` nodes to **`74` nodes**—**immediately freeing `26` whole nodes as a 24×7 dedicated "Anchor Training Pool"**, while overnight troughs need only `20–22` serving nodes, **releasing another `52–54` "Tidal Elastic Pool" nodes for 8–10 continuous hours every night!**

#### Lever 2 (Temporal): Five Lossless Switching Steps Driven by `/metrics`

InferGround natively exports per-DP-rank `num_requests_waiting`, `num_requests_running`, and `kv_cache_usage_perc` at `/metrics` with `--metrics-compat vllm` enabled by default—plugging directly into **llm-d router** and **Kubernetes Gateway API Inference Extension** to close a five-step lossless loop:

1. **Dual-signal hysteresis & Warm Standby**: Scale-down requires 10–15 minutes of sustained trough plus no predicted rebound; scale-up pre-warms nodes 15–20 minutes before morning ramp, backed by 15-second **P0 emergency preemption** on any queue/high-watermark spike, 1–2 Warm Standby boundary nodes, and a minimum training lease (e.g., ≥ 45 min) to prevent thrashing.
2. **Graceful Drain**: Gateway removes target nodes from new dispatch and waits for in-flight requests to drain naturally (`sum(num_requests_running) == 0`) before releasing HBM.
3. **Controlled second-to-minute training preemption**: Stateless RL Rollout / Teacher / RM workers flush in-progress trajectories in **5–10 seconds** and release nodes; SFT / DPO trainers checkpoint asynchronously at step boundaries (**20–60 seconds**) and exit cleanly.
4. **Rapid native Rust re-entry**: With model weights and `prepare` caches persisted on local NVMe and zero Python / zero JIT warmup jitter, InferGround nodes reload and re-enter traffic in **1–3 minutes**, invisible to online users.
5. **Isolated NVMe quotas**: Serving L3 prefix-cache storage and training checkpoint staging use dedicated partitions so hot shared prefixes remain warm on NVMe when nodes rejoin inference each morning.

### 4.3 Why PostGround Is Architected by Nature for Cross-Cluster Time-Shared Post-Training

Massive pre-training demands tight thousand-GPU synchronization (cross-node TP/PP/DP/EP), where microsecond WAN latency or a single preempted node crashes the run. **PostGround's end-to-end post-training architecture is built from the ground up for cross-cluster, time-shared elasticity**:

1. **Each 8-card node is a self-contained elastic atom**: One 8-card node runs full-parameter post-training and high-concurrency rollouts independently—nodes joining or leaving never disturb model sharding topology.
2. **`C-W` isomorphic train/serve weight layout**: A tidal node serves online traffic on InferGround by day and boots into PostGround Rollout or Trainer by night with **zero resharding and zero format conversion**.
3. **`C-R` native TITO + Partial Rollout + 1-step async (the three keys to cross-DC RL)**:
   - **70%–90%** of RL / Agent RL compute sits in zero-communication rollouts;
   - When morning peak preempts a tidal rollout node in Center B, a half-finished 60K multi-turn agent trajectory is never discarded—within 5 seconds it flushes via **TITO Partial Rollout** back to the global queue so an off-peak center or the Anchor pool completes it seamlessly;
   - Weight updates propagate across WAN via **compressed delta weights `ΔW = W_t - W_{t-1}`** (quantized + zstd-compressed to **1/10–1/20** of full size under small RL learning rates) paired with **1-step async (`Δv ≤ 1` + TIS/MIS + R3 replay)**, hiding WAN transfer completely behind rollout compute.
4. **`C-D` per-token `loss_weight` & deterministic resume (mathematically invariant elasticity)**:
   - **Intra-DC Elastic DP (SFT / DPO)**: The Anchor pool advances steadily by day; when tidal nodes join at night, the pool scales cleanly at optimizer step boundaries with `grad_accum ∝ 1/K` to preserve Global Batch Size—keeping **every mathematical gradient strictly identical** across 4× day/night node swings;
   - **Cross-DC DiLoCo dual-loop (SFT / DPO)**: Each center executes `H = 50–200` local inner steps over high-speed fabric and uploads pseudo-gradients only every 15–30 minutes—cutting cross-DC sync frequency by **50–200×** while letting early-reclaimed centers commit completed segments and exit gracefully;
   - **OPD & RM batch scoring**: Pure forward inference with zero gradient sync scales linearly across overnight centers.

### 4.4 The Hard Numbers: From Half-Idle Racks to a Free Half-Scale Training Cluster

#### 1. 24-Hour Utilization & Asset Ledger for a 100-Node `8×B200` Data Center (Conservative Baseline)

Assuming 12h daytime peak (100% load), 4h shoulder (55% load), and 8h overnight trough (25% load), with a conservative **`1.35×`** InferGround high-load throughput gain and a 5% switching overhead deduction:

| Operating Model | Daytime Peak Serving Nodes | 24×7 Dedicated Training Nodes | Overnight Tidal Training Nodes (8–10h) | 24h Effective Serving Share | 24h Effective Training Share | **24h Aggregate Utilization** |
|---|---:|---:|---:|---:|---:|---:|
| **1. Traditional Pure-Inference Center** (generic open engine, no tidal) | 100 nodes (75%–80% load) | 0 nodes | 0 nodes (~70 idle overnight) | ~48% | 0% | **~48%** |
| **2. Switch to InferGround Only** (no tidal scheduling) | 74 nodes | 26 nodes (statically freed) | 0 nodes (~52 still idle overnight) | ~36% | 26% | **~62%** |
| **3. InferGround + Tidal Scheduler + Tidal-PostGround** | 74 nodes (22 Base + 52 Tidal) | **26 nodes (Anchor Pool)** | **52 nodes (elastic node join)** | ~36% | **~50%–54%** | **~86%–90%** |

> **Concrete financial and compute payoff**:
> With **zero incremental hardware CapEx (CapEx = 0) and zero daytime SLA compromise**, InferGround + PostGround unlocks the equivalent of a **24×7 dedicated `~45–50` 8×B200 cluster (`360–400` B200 GPUs)** inside the exact same 100-node data center!
>
> Data centers break out of thin-margin token retail into **three compounding revenue layers**:
> 1. **Core serving efficiency**: InferGround lifts per-GPU token throughput and revenue density by `1.12×–1.63×` (B200) and up to `1.73×–4.78×` (M890P PD);
> 2. **Monetizing off-peak silicon**: Overnight tidal compute converts from fire-sale API pricing into high-margin **custom industry SFT/DPO/RL delivery** or a **continuous proprietary RL flywheel**;
> 3. **Even stronger compounding on domestic large-HBM centers**: On `8×M890P` fleets, InferGround's PD-disaggregated efficiency frees an even higher static node fraction than on B200—while off-peak nodes run `7.2 MB` pure-Rust PostGround at `3.07×` FSDP2 / `3.18×` SGLang for full-parameter post-training, turning underutilized domestic AI centers from low-margin bare-metal rental into high-yield compute engines.

#### 2. Explicit Scope Boundaries & Three-Phase Rollout

Engineering discipline means knowing what *not* to force onto tidal infrastructure. Tidal-PostGround explicitly excludes: (1) giant dense pre-training requiring cross-node TP/PP; (2) strictly zero-staleness (`Δv = 0`) synchronous RL across WAN; and (3) micro-idle gaps shorter than 20 minutes (filtered automatically by hysteresis and minimum lease durations).

A pragmatic three-phase rollout minimizes operational risk:
- **Phase 1 (Single-DC Node-Level Tidal Loop)**: Migrate serving to InferGround with `/metrics` + `llm-d`/K8s Gateway; deploy the three-pool Drain/Preempt controller and absorb overnight capacity with local OPD/RM scoring and PostGround Elastic SFT/DPO.
- **Phase 2 (Cross-Cluster Async RL Federation)**: Run the statically freed Anchor pool as Learner; bring up the `C-R` Global TITO Broker and compressed `ΔW` distribution tree to federate overnight tidal nodes across data centers as Remote Rollout Workers.
- **Phase 3 (Cross-Region Peak-Valley Relay)**: Add cross-DC DiLoCo outer-loop synchronization and exploit offset diurnal curves across workloads and time zones to operate a **24-hour self-evolving post-training network that continuously follows off-peak compute**.

---

## 5. Architecture Evolution: Cross-Cluster Heterogeneous Accelerator Federation — Unifying Mixed Silicon Islands

In reality, most large enterprises and AI data centers face not only diurnal traffic swings inside one homogeneous cluster, but also an acute legacy-asset dilemma: **data-center halls almost always hold accelerators from multiple vendors and generations accumulated over years**—for instance, racks of `NVIDIA B200 / H100 / H20`, `T-Head M890P`, `MetaX C500`, and other domestic chips sitting side by side.

A natural architectural question follows: **under PostGround’s design, can we go one step further and run joint post-training across multiple clusters equipped with different vendors and models of accelerators?**

**The answer is unambiguously yes—and by virtue of PostGround’s existing contracts, cross-cluster heterogeneous post-training is not only viable, it is an order of magnitude cleaner than on stitched open-source stacks.** Still, first-principles discipline requires separating golden workloads, genuine cross-chip mathematical hurdles, and hard boundaries that must never be crossed.

### 5.1 Why PostGround Naturally Enables Cross-Cluster Heterogeneous Federation

Stitched open-source stacks (Megatron-LM / FSDP2 + vLLM / SGLang + Ray) are nearly impossible to federate across heterogeneous silicon because **they depend on a unified cross-node collective domain and a single framework runtime**: NVIDIA’s NCCL, T-Head’s PCCL, MetaX’s MCCL, and Huawei’s HCCL cannot interoperate natively. Forcing cross-vendor collectives falls back to host CPU Gloo over commodity Ethernet, collapsing MFU immediately.

PostGround sidesteps that deadlock from the ground up:

1. **Autonomous within clusters, zero collectives between clusters**: Every cluster—down to each 8-card server—is a self-contained elastic atom **running its own hardware-compiled native PostGround binary and local high-speed collective library** (e.g., Cluster A on `b200x8` + NCCL, Cluster B on `m890px8` pure-Rust + PCCL, Cluster C on `c500x8` + MCCL). No cross-vendor collective domain is ever formed across clusters.
2. **Only 100% hardware-agnostic logical protocols cross cluster boundaries**: WAN links never carry chip-private tensor layouts or vendor collective primitives—only three clean logical data contracts:
   - **TITO trajectories**: pure Token IDs + per-token FP32 `behavior_logp` + Reward + MoE R3 routing indices;
   - **Canonical logical weights / deltas `ΔW`**: sparse low-bit compressed deltas defined over the Canonical Safetensors logical view;
   - **DiLoCo outer-loop pseudo-gradients `ΔW_i`**: weight differences strictly in logical parameter space.
3. **Strict cross-platform semantic parity**: Every hardware line shares the exact same pure-Rust tokenizer (`inferground-hf-tokenizer`), the same lossless packing boundary contract (`C-D`), and the same native format fidelity policy (sensitive `A_log`/`dt_bias` layers preserved in FP32, `mtp.*` preserved intact), eliminating silent format drift across clusters.

![PostGround Cross-Cluster Heterogeneous Federation Architecture: Autonomous Clusters with Zero Inter-Cluster Collectives](/assets/diagrams/postground-heterogeneous-federation-en.svg)

### 5.2 Workload Suitability Matrix for Cross-Cluster Heterogeneous Post-Training

| Post-Training Workload | Typical Heterogeneous Division of Labor | Suitability & Economics | Core Mechanism & Scope Boundary |
|---|---|---|---|
| **1. Async RL / Multi-Turn Agent RL** (**Top Recommendation, Highest ROI**) | High-FLOPS cards as **Anchor Learner** (e.g., `8×B200` or `8×M890P`) + cost-effective / off-peak heterogeneous fleets as **Remote Rollout & Reward Workers** (e.g., `8×M890P`, `8×C500`, older H100/H20) | **Very High** (often **beats homogeneous flagship fleets** on cost-performance) | Rollout accounts for 70%–90% of RL compute with zero inter-node communication; **Pull work-stealing** lets faster cards pull more prompts and slower cards pull fewer—**zero straggler cliff**, pairing low-cost serving silicon with flagship backprop silicon |
| **2. Online Distillation (OPD) & RM Batch Scoring** | High-HBM silicon (e.g., `144G` `8×M890P`) serves full-size flagship Teacher / RM scoring + another heterogeneous cluster (e.g., `8×C500` or `8×B200`) trains the Student | **Very High** (nearly turn-key, near-linear scaling) | Stateless forward-only decoupling; clusters exchange only `(tokens, teacher_logprobs/rewards)` with zero gradient sync or optimizer coupling |
| **3. Large-Batch Full-Param SFT / DPO** | `8×B200` cluster + `8×M890P` / `8×C500` clusters cooperating via **Token-Weighted / Async DiLoCo Dual-Loop** | **Viable** (well-suited for large-batch long-horizon SFT / DPO) | Each cluster runs `H = 50–200` inner steps on its own optimal local parallelism, uploading logical pseudo-gradients `ΔW_i` only every 15–30 min; **token-weighted outer momentum** cleanly absorbs heterogeneous throughput gaps |
| **4. Tight Per-Step Sync DP / Cross-Cluster TP·PP·EP** | Attempting synchronous All-Reduce or single-layer tensor/pipeline/expert splitting across different chip vendors in one optimizer step | **Infeasible / Prohibited** | Incompatible collectives + WAN latency + slow cards locking fast cards collapse MFU immediately; strictly excluded from architecture scope |

### 5.3 Three Physical and Mathematical Hurdles Across Heterogeneous Chips — and PostGround’s Solutions

Making heterogeneous post-training work in production is not about networking glue—it comes down to conquering three hard physical and mathematical obstacles:

1. **Cross-Chip Train/Rollout Numeric Drift (Cross-Chip Mismatch) — The #1 Killer of Heterogeneous RL**
   - When rollouts run on Chip B (e.g., `M890P` or `C500`) while the Learner runs on Chip A (e.g., `B200`), differing GEMM accumulation orders, attention tiling, or sampling precisions (e.g., FP8 rollout vs BF16 training) introduce small systematic `logp` discrepancies on identical sequences. In MoE models, even a `1e-3` logit perturbation near a routing boundary can flip Top-K expert selection, amplifying gradient variance or collapsing policy convergence.
   - **PostGround’s three-layer mathematical guardrail**:
     - **TIS / MIS importance-sampling correction**: Contract `C-R` mandates returning exact FP32 per-token `behavior_logp` from rollout; the Learner applies clipped/masked ratio corrections `r_t = exp(logp_learner - logp_rollout)`, rigorously absorbing cross-chip numeric drift as bounded off-policy variance;
     - **Mandatory MoE R3 (Routing Replay)**: Rollout attaches per-layer selected expert indices directly to every TITO trace; the Learner replays those exact routes during forward/backward policy-gradient computation, eliminating gradient spikes caused by cross-chip router flips;
     - **Cross-chip KL admission gate & live telemetry**: Before joining the federation, every new accelerator family passes an offline parity check comparing `|Δlogp|` and KL divergence on shared weights and fixed prompts to verify it sits inside TIS/MIS bounds; during live runs, KL is monitored per `chip_arch` with automatic down-weighting or quarantine on anomalies.

2. **Heterogeneous Sharding Layouts & Precision Capabilities**
   - The exact same 35B MoE model may use completely different memory layouts and parallelism strategies across `8×B200`, `8×M890P`, and `16×C500` (e.g., `EP8` vs `DP8`, native FP8 Tensor Cores vs pure BF16).
   - **Solution**: Establish a federation-wide **Canonical logical weight baseline (BF16 backbone + native FP32 sensitive layers)**. Clusters only transfer hardware-agnostic logical deltas `ΔW`; each heterogeneous node unpacks `ΔW` according to its local topology and applies `W += ΔW` in-place into its fixed-pointer `C-W` weight slots—with zero graph recapture and zero service restart.

3. **Fast-vs.-Slow Silicon Straggler Tails**
   - **Async RL**: **Pull work-stealing** eliminates the straggler effect by construction—if `8×B200` generates 100 trajectories/min and `8×C500` generates 20 trajectories/min, the Broker merges both smoothly into the replay pool and fast chips never wait for slow ones;
   - **Cross-cluster SFT / DPO (DiLoCo)**: Replace barrier-synced equal step counts with **time-window alignment + token-weighted (or async) DiLoCo**—allowing faster clusters to process more tokens and slower clusters fewer within the same window, then aggregating pseudo-gradients weighted by exact trained token counts under `C-D`’s strictly invariant per-token `loss_weight` normalization.

### 5.4 Four Upper-Layer Building Blocks from Single-Node Closure to Production Heterogeneous Federation

With full-parameter 8-card post-training and lossless HF export already verified on B200, C500, and M890P, scaling into cross-cluster heterogeneous federation requires zero rewrites to the single-node engines—only four clean upper-layer modules:

1. **Canonical Logical Delta Codec (`Delta-W Codec`)**: Reuses each hardware line’s existing E1 HF logical tensor mapping to upgrade full Safetensors export/reload into sparse low-bit per-layer `ΔW` compressed transport plus local in-place `W += ΔW` injection;
2. **Global TITO Broker (with Heterogeneous Telemetry & R3 Extensions)**: Lifts the in-process TITO session queue into a cross-DC Rust service supporting asynchronous prompt pulls, `(token_ids, behavior_logp, r3_routes, weight_version, chip_arch)` uploads, cross-DC Partial Rollout handoff, and per-chip KL monitoring;
3. **Automated Cross-Chip Parity Gate (`Cross-Chip Parity Gate`)**: Provides an automated offline admission test for newly onboarded accelerator fleets (checking `logp` error, KL divergence, and reward agreement) so new hardware never contaminates gradients;
4. **DiLoCo Outer-Loop Coordinator (for Heterogeneous SFT / DPO)**: Lets heterogeneous sub-clusters register by compute weight, submit logical pseudo-gradients asynchronously, and run outer-loop Nesterov momentum updates.

> **Commercial and strategic impact**: With this federation layer, mixed legacy fleets accumulated across data centers (multiple NVIDIA generations + diverse domestic accelerators) stop acting as fragmented islands and instead specialize by physical strength—**flagship training cards serve as 24×7 Anchor Learners while legacy, domestic, and overnight off-peak cards power heterogeneous Remote Rollout, full-size Teacher/RM scoring, and DiLoCo sub-clusters**—extending “if it has compute, it can run post-training” from single nodes to **unified cross-cluster heterogeneous compute networks**.

---

## 6. Conclusion: The InferGround × PostGround × HardwareGround Triad

LLM infrastructure is moving past the brute-force era of stacking GPUs and stitching Python frameworks into a precision systems era defined by **physical rooflines and 24-hour fleet efficiency**:

- **[HardwareGround](/blog/hardwareground/)** unifies diverse accelerators from the metal up through open source and standardized operator contracts, dismantling third-party black-box library walls;
- **InferGround** pushes single-node online serving to the physical ceiling in the **spatial dimension**, statically reclaiming whole servers;
- **[PostGround](/blog/postground/)** carries the baton across **full-pipeline post-training and the temporal dimension**—shattering the myth that non-NVIDIA silicon cannot run serious post-training via its "One Model × One Device × One Codebase" architecture, and weaving reclaimed daytime Anchor pools and idle nighttime Tidal pools into an unstoppable model-evolution engine via **[Tidal-PostGround](/blog/tidal-compute-inferground-postground/)**.

**Serving hundreds of millions of peak requests on InferGround by day, and automatically running full-parameter alignment and multi-turn Agent RL for the next stronger generation on PostGround by night across the exact same hardware—that is the end-state of high-utilization, high-ROI, self-evolving AI compute infrastructure.**
