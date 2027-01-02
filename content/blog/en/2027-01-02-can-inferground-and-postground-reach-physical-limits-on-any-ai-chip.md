---
title: "Why InferGround and PostGround Port Across Accelerators Almost Effortlessly — And Can They Reach Physical Limits on Any AI Chip?"
date: 2027-01-02
order: 2
author: InferGround Team
tags: [Systems Engineering, Architecture, HardwareGround, PostGround, AI Hardware]
slug: can-inferground-and-postground-reach-physical-limits-on-any-ai-chip
translation: can-inferground-and-postground-reach-physical-limits-on-any-ai-chip
summary: "From NVIDIA 8×B200 (SM100), T-Head 8×ZW-M890P (39 large SMs / 144 GiB), and MetaX 8×C500 (MACA Wave64) all the way to non-SIMT Enflame 8×L600 (TTCU410 24-CP + DMCE), InferGround and PostGround landed with almost zero structural friction and pushed four radically different chips toward their hardware roofs. We unpack the five architectural root causes and give a rigorous, honest answer to whether any AI accelerator can reach its physical limit—with four minimal prerequisites and three scientific red-lines."
featured: true
---

> **Overview**: While building InferGround (serving) and PostGround (full-pipeline post-training), our team experienced something counterintuitive. Across the industry, conventional wisdom holds that bringing frontier LLM serving and full-pipeline RL post-training to non-NVIDIA silicon takes 12 to 24 months of painful framework surgery. Yet as we moved across **NVIDIA 8×B200 (Blackwell SM100)**, **T-Head 8×ZW-M890P (PPU/SAIL with 39 large SMs)**, **MetaX 8×C500 (MACA Wave64)**, and even a genuine non-SIMT domain-specific architecture—**Enflame 8×L600 (TTCU410 with 24 Compute Processors, explicit DMCE DMA, and TCLE `.turbo` kernels)**—our stack came up almost without structural obstacles and delivered multi-fold gains over mainstream open-source frameworks on real silicon.
>
> That raises two sharp questions worth answering with total intellectual honesty:
> 1. **Why did porting InferGround and PostGround across radically different chips—even across SIMT and non-SIMT paradigms—encounter so little friction?** Was it luck, or an inevitable consequence of the architecture?
> 2. **Can we conclude that InferGround and PostGround can run inference and post-training on ANY AI accelerator and reach its physical limit?**
>
> Rejecting both cheap “magic software” hype and outdated CUDA ecosystem fatalism, this essay gives a precise, physics-grounded answer—including the exact four hardware prerequisites and three scientific red-lines that keep the claim honest.

---

## 1. First, the Evidence: How Different Are the Four Platforms We Already Shipped On?

A common assumption is that porting felt smooth because the accelerators were basically clones. Look at the physical specifications of the four platforms where our stack is already certified on real hardware—they span both **SIMT GPU-like architectures** and **non-SIMT DSA silicon**, diverging on almost every physical axis:

| Platform & Architecture | Compute & Low-Level Stack | Memory & Interconnect | Verified InferGround / PostGround Results |
|---|---|---|---|
| **NVIDIA `8×B200`** (SIMT · Blackwell) | SM100 · Warp32 · TMA async engine · native FP8 / NVFP4 Tensor Cores; CUDA / NCCL / NVSHMEM | `183 GiB` HBM3e/card (~`7.21 TB/s` measured read), `1,000 W` TDP wall; NVLink 5 full mesh (`611 GB/s` measured All-to-All) | InferGround serving `1.12×–1.63×` open peers; PostGround full DPO **`3.80×`**, SFT+MTP **`3.46×`** ms-swift |
| **T-Head `8×ZW-M890P`** (SIMT · PPU/SAIL) | **39 massive SMs** (`256 KiB` smem/SM), severely penalizing tiny kernels & low-parallelism reductions; SAIL / PCCL (zero Python / PyTorch) | **`144 GiB`** HBM/card (`1,152 GiB` / node); two 4-Clique ICN2 islands + 4 bridges (`126.3–133 GB/s` PCCL) | InferGround PD serving **`1.73×–4.78×`** best peer; PostGround `7.2 MB` pure-Rust ELF SFT **`3.07×`** FSDP2, rollout **`3.18×`** SGLang; prod V5.2 `22.72 min`, `14/16 (87.50%)` |
| **MetaX `8×C500`** (SIMT · MACA) | **Wave64 execution** · `64 KiB` smem · no native FP8 Tensor Cores (pure BF16); MACA / MCCL / `mcGraph` | `64 GiB` HBM2e/card (~`63.2 GiB` usable); dual-NUMA `8+8`, `52.9 GB/s` intra-island MXLink vs. **`4.42 GB/s`** cross-NUMA UPI | PostGround pure SFT **`53.04%–55.63% MFU`**, `mcGraph` rollout **`132.5×`** speedup, `74.86 GB/s` full-duplex swap; full SFT **`1.74×`** faster than PyTorch 80M LoRA |
| **Enflame `8×L600`** (**Non-SIMT** · TTCU410) | **24 CPs/card + explicit DMCE DMA + TCLE (`.turbo`)**, `335 TFLOPS` BF16 / `670 TFLOPS` FP8 per card; TokenTurbo / `turbocc` / TFCCL (zero Python / Torch) | **`144 GiB`** HBM3e/card (`3.6 TB/s`, measured read peak `2,896.7 GB/s` = **`80.5%`**); `800 GB/s` bidir fabric (HW ESL/SDMA `20–30 us`) | `753.67B GLM-5.3` certified via `libhg_enflame.so` on HardwareGround 3 gates (**`97.1%` BF16 peak**); InferGround Wave 9 beats on-node SGLang **`1.56×–9.83×`** (`11.20×` at C256) and vendor `vLLM 0.26` short tiers by **`+34.3%–+47.4%`**; `8P` `100%` util (`173.7K in/s` h90), `8D B=128` **`5,740.9 dec_steady`** |

Look closely at those four hard facts:
- `C500` runs **Wave64**, lacks FP8 Tensor Cores, has only `64 GiB` HBM, and hits a brutal `4.42 GB/s` cross-NUMA UPI cliff;
- `M890P` has only **39 giant SMs** with `256 KiB` smem/SM—and its container’s vendor library lacked `head_dim=256`, silently falling back to CPU;
- `B200` is a Warp32, `183 GiB`, native FP8/FP4, `1.8 TB/s` NVLink 5 powerhouse;
- **`Enflame L600 (TTCU410)` is not even a SIMT GPU**—it is a dedicated **24-CP + explicit DMCE DMA + TCLE `.turbo` + bucketed static-graph** accelerator. Yet our pure-Rust, zero-Python/Torch engine passed all three HardwareGround gates (`97.1%` BF16 peak, `80.5%` HBM3e read peak) for the **753.67B `GLM-5.3`** model, beating on-node `sglang_ttcu` by **`1.56×–9.83×`** and beating the official vendor `vLLM 0.26` short fixed-length report by **`+34.3%–+47.4%`** (to stay strictly honest on scope: L600 is currently production-verified for InferGround serving and HardwareGround certification; PostGround training has not yet run on L600, though the serving certification already breaks the core non-SIMT barrier).

In the stitched open-source ecosystem, bringing one clean architecture across four radically different platforms—including non-SIMT DSA silicon—and outperforming native baselines by multiples is treated as near-impossible. Yet we landed all four cleanly without hitting a single structural dead end. **Why?**

---

## 2. Why Porting Across Silicon Felt Nearly Frictionless: Five Architectural Root Causes

Put bluntly: **90% of the pain when porting traditional AI frameworks to a new chip has nothing to do with silicon diversity—it is self-inflicted software tax created by an 8-layer tightly coupled stack.**

InferGround and PostGround cross hardware boundaries smoothly because five deliberate architectural choices amputate every non-essential layer of friction from day one:

![Why InferGround and PostGround Port Across Silicon Almost Effortlessly: 8-Layer Monolith vs. 80%+20% Driver Decoupling](/assets/diagrams/portable-five-pillars-en.svg)

### Root Cause 1: We Amputated the 7 Layers of Bloated Middleware That Cause 90% of Porting Friction

Traditional open-source serving and RL stacks trap new silicon behind an 8-layer dependency wall: `Python/GIL → Ray → vLLM/SGLang → Megatron/DeepSpeed/FSDP2 → TransformerEngine/FlashAttention → thousands of PyTorch dynamic ops → collective patches → base driver`. Layers 01 through 07 are pure middleware overhead—a single `transformers`/`vLLM`/`SGLang` version conflict or one missing FSDP2/DeepEP primitive stalls the entire pipeline.

As we detailed in [Writing an LLM Inference Engine Like a Hardware Driver](/blog/writing-an-llm-inference-engine-like-a-hardware-driver/) and [PostGround Technical Deep Dive](/blog/postground-architecture-hardware-tidal-compute/), our stack enforces a clean **“80% + 20%” split**:
- **80% pure-Rust hardware-agnostic core (reused untouched across every chip)**: OpenAI/Anthropic HTTP serving, byte-exact tokenization, grammar masking, continuous batching, multi-tier async prefix caching, adaptive chained MTP speculative control flow, plus PostGround’s GRPO/DAPO/DPO/R3/TIS math, lossless packing (`C-D`), native TITO session server (`C-R`), bitwise checkpointing, and lossless HF Safetensors round-trip—**compile once for any target with zero logic rewrites**.
- **Bottom 20% via an ultra-thin pure-C99 ABI ([HardwareGround](/blog/hardwareground/))**: zero Python, zero `libtorch`, zero `libc10`, zero Ray. A new chip—whether a SIMT GPU or a non-SIMT TTCU like Enflame L600 exporting `libhg_enflame.so`—only connects device memory/streams, base collectives (`nccl`/`pccl`/`mccl`/`tfccl`), base GEMM, and ~10–15 fused kernels.

### Root Cause 2: “One Model × One Device × One Codebase” Collapses Porting Scope from `O(M × D)` to `O(1)`

Generic frameworks force every new accelerator to pass regression matrices across 100+ legacy models, a dozen parallelism combinations, and dynamic-shape branches (`O(M × D)` explosion). Any kernel optimization risks breaking unrelated models.

Under [Why One Model, One Device, One Codebase](/blog/why-one-model-one-device/), every target locks **one concrete architecture** to **one concrete device topology** at compile time—hidden sizes, head dimensions, expert counts, vocabulary size (`V = 248,320`, or `154,880` for GLM-5.3), SRAM capacity, native KV layout (such as `656 B/tok` `fp8_ds_mla`), and static HBM Arena offsets are compile-time constants. Zero legacy compatibility drag, zero cross-model regressions, and strictly `O(1)` bring-up complexity.

### Root Cause 3: Hardware-First — Adapt the Topology to Silicon Physics, Never Force Silicon to Cosplay NVIDIA

Generic stacks hardcode NVIDIA assumptions (NVLink mesh, Warp32, native FP8, DeepEP) into rigid TP/PP/FSDP templates, then blame non-NVIDIA silicon when performance collapses.

Following [Hardware-First Performance Engineering](/blog/hardware-first-performance-engineering/), our bring-up begins at `P0` by measuring every physical constant of the chip—then **deriving the optimal parallelism and kernel design backwards from physics**:
- Measuring **C500’s** `4.42 GB/s` cross-NUMA UPI cliff, `52.9 GB/s` intra-island MXLink, Wave64 width, and BF16-only compute → **zero TP, zero cross-NUMA**, pure BF16 `DP8 + ZeRO-1` inside a single island, custom Wave64 2D `(C/64, 64)` zero-scratch `Conv1d` (`12.90×` faster), and `8×DP1 mcGraph` zero-comm rollouts (`132.5×` faster);
- Measuring **M890P’s** `144 GiB` HBM and 39 huge SMs (`256 KiB` smem/SM) → two-stage sharded parallel `RMSNorm dW` reduction (`bwd_gdn` `5.13×` faster) and stream-ordered caching allocation removing ~1,500 `malloc/free` calls and 62 hidden stream syncs per step;
- Measuring **B200’s** SM100 TMA and `1.8 TB/s` NVLink 5 → NVSHMEM-fused EP8 Mega MoE and byte-packed KV pages;
- Measuring **Enflame L600’s** 24-CP + DMCE + `800 GB/s` fabric—and proving via empirical probes that direct remote CP-DMCE P2P writes (`3.75–8.0 ms`) are `150×` slower than TFCCL hardware ESL/SDMA (`20–30 us`), and that software-unpacked W4A8 runs `6.6%–33.3%` slower than native FP8 → cleanly bypassing PyTorch-bound DeepEP and slower W4A8 to ship **DP8 Attention + EP8 MoE (zero TP)**, grouped `4× tfcclAllGather` + 24-CP DMCE-burst prep (`503 GB/s` zeroing; slashing 21-layer decode indexer latency from `5.44–22.85 ms` down to `1.16–3.17 ms`), a 7-bucket TTCU Static Graph covering `160K` context, and a 1-launch all-layer 3-tier async Radix HiCache (`+0.41%` worst-case loss under 100% forced eviction).

**Code aligned with silicon physics glides; generic templates fighting silicon physics hit walls at every turn.**

### Root Cause 4: Off-Device Closure Clears Over 90% of Bugs Before Touching Silicon — Plus Fail-Loud Guardrails

Hardware bring-up feels chaotic when teams debug math bugs, shape bugs, silent CPU fallbacks, memory-ordering hazards, and host bottlenecks simultaneously on live accelerators.

We decouple them rigorously:
1. **Off-device mathematical closure**: Using a `CPU FP64 twin` (`rel-L2 < 1e-12`), finite-difference gradient checks (`< 1e-6`), `MOCK=1`, and `0-GPU CI`, the entire forward/backward graph, every loss term, and bitwise checkpoint resume are proved bug-free on CPU before running on hardware;
2. **Fail-Loud zero-overhead counters + `hg-verify` three gates + constructive bisection**:
   - On M890P, the moment `libtransformer_engine.so` silently fell back to CPU for `hd=256`, our dispatch counter tripped so we bypassed it directly (`4,500×` speedup);
   - On Enflame L600, our 10/10 E2E parity suite and layer-by-layer bisect caught three subtle silicon-level bugs cleanly: a missing `tcle::fence<0>()` before DMCE→SRAM scalar reads (restoring 66 consecutive layers to `0/6144` bit-exactness), non-deterministic `tfcclReduceScatter(BF16)` without `TFCCL_DETERMINISTIC_ENABLE=1` (enabling it restored `6144/6144` bit-exactness while cutting up to `428.1 ms` at `T=1024`), and `2.3–48 s` random stalls inside 1-integer GPU collectives (eliminated completely via a `~1.5 us` lock-free POSIX `ShmSync` barrier);
   - Mandatory three-metric watchdogs (Client CPU / System CPU / Accelerator Util) reject any host-bound false benchmark.

### Root Cause 5: Highly Convergent Core Primitives Plus AI-Assisted Kernel Engineering

As argued in [NVIDIA Has No Moat](/blog/nvidia-has-no-moat/), modern LLM inference and post-training boil down to **~10–15 convergent physical primitives** (Dense GEMM, Grouped MoE GEMM, Attention / MLA / GDN linear attention, All-to-All / All-Reduce / AllGather+ReduceScatter, and memory-bound Norm / RoPE / Conv1d / Chunked LCE / index-remap epilogues).

Pairing **HardwareGround’s executable contract** with **AI-assisted kernel generation/porting** and **0-GPU offline harvesting** (such as FLA GDN kernels, DeepGEMM `k_grouped` kernels, and native TCLE `.turbo` kernels on L600) compresses building those ~15 device primitives from years down to weeks.

---

## 3. Answering the Core Question Directly: Can InferGround and PostGround Reach Physical Limits on Any AI Accelerator?

Now let us answer the strategic question with zero hand-waving:

> **Can we conclude that “InferGround and PostGround can run inference and post-training on ANY AI accelerator and reach its physical limit”?**

The accurate, scientifically defensible answer is **Conditional Universality**:

> **YES — under four clear, minimal hardware and driver prerequisites. InferGround and PostGround are not magic software that turns flawed silicon into gold; they are a repeatable, hardware-agnostic methodology and native architecture—now proven across both SIMT and non-SIMT silicon—for extracting physical limits. On ANY AI accelerator that satisfies four minimal entry tickets, this stack can deliver stable, high-efficiency serving and full-pipeline post-training, systematically pushing measured performance toward that specific chip’s Reachable Physical Upper Bound.**

Here are the **four minimal entry tickets** required from any AI accelerator:

![Can InferGround and PostGround Reach Physical Limits on Any AI Accelerator? Four Prerequisites and Three Hardware Tiers](/assets/diagrams/any-chip-readiness-spectrum-en.svg)

1. **Ticket 1: An open, programmable low-level kernel compilation path**
   The chip does *not* need CUDA compatibility or a PyTorch ecosystem—but it *must* allow engineers (and AI) to author, compile, and launch custom fused device kernels (CUDA/PTX/SASS, MACA, SAIL, TCLE, HIP/ROCm, AscendC, Pallas/Triton-class compilers, or vendor C99/ASM interfaces). Without custom fusion, memory-bound ops (Norm/RoPE/Conv1d/LCE/sampling/metadata packing) cannot hit HBM bandwidth roofs.
2. **Ticket 2: Explicit memory management, async streams, and low-overhead command submission**
   The driver must expose explicit device allocation, pinned host DMA, non-blocking asynchronous streams, and either static graph capture/replay (CUDA Graph, `mcGraph`, or L600’s 7-bucket TTCU Static Graph) or microsecond-level command queues—never forcing hidden host synchronizations on every kernel launch.
3. **Ticket 3: Functional high-throughput matrix compute (GEMM) and non-blocking collectives**
   The chip must provide numerically sound matrix compute (in any mainstream training/serving precision: BF16/FP16/FP8/INT8/FP4) plus working multi-chip collectives or P2P/RDMA transport (NCCL, PCCL, MCCL, TFCCL, RCCL, HCCL, etc.) free of multi-process deadlocks.
4. **Ticket 4: Observable hardware counters and deterministic execution**
   Engineers must be able to measure real HBM bandwidth, real GEMM FLOPS, real interconnect throughput, and real accelerator utilization (such as L600’s `hg-verify` Gate 3 measuring `325.21 TFLOPS` BF16 and `2,896.7 GB/s` HBM3e read peak)—plus run deterministic numeric parity checks. Without physical measurement, “approaching physical limits” is guesswork.

**Whenever these four tickets hold—regardless of vendor or whether the ISA is SIMT or dedicated DSA—InferGround and PostGround have everything required to bring up serving and full-pipeline post-training and push the silicon close to its true ceiling.**

---

## 4. Three Scientific Red-Lines: Rejecting “Software Omnipotence”

Serious systems engineers never oversell a strong methodology into a borderless slogan. To keep this conclusion rock-solid, three explicit boundaries must stand alongside it:

### Red-Line 1: “Physical Limit” Means THAT Chip’s Own Reachable Upper Bound — Never Breaking Physics

- No software can manufacture HBM bandwidth, on-chip SRAM, or interconnect links absent from the silicon;
- Every chip is judged against two objective yardsticks: its **Theoretical Upper Bound** (datasheet peak FLOPS / HBM / fabric) and its **Reachable Upper Bound** (the realistic ceiling under real sequence lengths, MoE load balance, TDP walls, and topology);
- **The breakthrough of InferGround + PostGround is utilization extraction**: generic frameworks frequently strand a new accelerator at **10%–35%** of its reachable ceiling, whereas our driver-level stack systematically pushes measured efficiency to **80%–95%** of that chip’s own ceiling—turning domestic or non-NVIDIA cards from “barely runs slow LoRA or collapses at high concurrency” into production engines beating PyTorch LoRA in full-parameter SFT and driving 753B serving at `98.88%–100%` utilization (`1.56×–9.83×` faster than generic stacks).

### Red-Line 2: SIMT GPU-Like Chips vs. Non-SIMT DSA / NPUs / TPUs (Already Proven on Enflame L600)

“Equally reachable” does not mean “identical bring-up effort.” AI accelerators honestly fall into three clear tiers:

1. **Tier 1: SIMT / GPU-Like Architectures (Proven End-to-End — Weeks)**
   NVIDIA Blackwell/Hopper, MetaX C500 (MACA), T-Head M890P (PPU), AMD Instinct (ROCm), etc. Despite major differences in Warp32 vs. Wave64, SM counts, SRAM budgets, and fabrics, all share SIMT execution and async streams. The 80% pure-Rust core reuses untouched and the bottom 20% ports cleanly in weeks—delivering `3×+` gains across both serving and full-pipeline post-training on three distinct architectures.
2. **Tier 2: Non-SIMT DSA / Systolic / Cube+Vector / Static-Graph NPUs, TPUs, and ASICs (Proven Live on Enflame L600 — Weeks to 1–2 Months)**
   **Enflame L600 (TTCU410: 24-CP + explicit DMCE + TCLE)**, Huawei Ascend NPU, Google TPU, AWS Trainium, and custom AI ASICs.
   - **Enflame L600 already proved the hardest half of the thesis on live silicon**: even when the underlying hardware is *not* a SIMT GPU at all, the upper **80% pure-Rust core** (HTTP serving, continuous batching, 3-tier async Radix HiCache, adaptive chained MTP, parity harness) reused untouched. Via [HardwareGround’s](/blog/hardwareground/) pure-C99 ABI (`libhg_enflame.so`), L600 passed all three gates (`21/21` Gate 1, `12/12` Gate 2 with zero Python/Torch, Gate 3 **`97.1%` BF16 peak and `80.5%` HBM3e read peak**), serving 753.67B `GLM-5.3` at `98.88%–100%` TTCU utilization—beating on-node `sglang_ttcu` by `1.56×–9.83×` and official vendor `vLLM 0.26` short tiers by `+34.3%–+47.4%`;
   - **What requires real engineering (and an honest scope note)**: the bottom 20% must honor each chip’s native execution model—explicit 24-CP DMCE bursts and `tcle::fence<0>()` ordering plus 7-bucket static graphs up to `160K` on L600, or Cube/Vector on-chip DMA double-buffering and `hg_weight_repack` tiling on Ascend/TPU. And to remain completely transparent: on L600 we have certified InferGround serving and HardwareGround; PostGround training on L600 remains future work along the exact same ABI contract—**non-SIMT silicon reaches its own physical ceiling too, through genuine native kernel co-design rather than mechanical syntax translation.**
3. **Tier 3: Sealed Black-Box Stacks or Broken Drivers (The One True Hard Wall)**
   If a vendor seals off custom fused kernels altogether, forces synchronous host stalls on every call, deadlocks under multi-process concurrency, or exhibits hardware numeric corruption (NaN/inf bugs in BF16/FP8 accumulation), **no software engine can reach physical limits until the vendor unlocks and fixes the driver stack.** On such stacks, `hg-verify`’s three automated gates fail loud on day one and expose the exact defect.

### Red-Line 3: “No Obstacles” Does Not Mean “Zero Work” — It Means Deterministic Engineering Instead of Ecosystem Gambling

We certainly hit real hardware quirks across B200, M890P, C500, and Enflame L600—C500’s cross-NUMA bandwidth cliff and Wave64 reductions, M890P’s `hd=256` black-box fallback and 39-SM parallelism limits, B200’s CUDA 13 `-arch` PTX downgrade trap, and L600’s missing `tcle::fence<0>()` and non-deterministic `ReduceScatter`. What “almost no obstacles” really means is this: **we never once hit an unsolvable ecosystem deadlock requiring us to wait months for an upstream Python framework release.** Every bottleneck surfaced transparently under physical probes, layer bisection, and Fail-Loud counters, and closed cleanly in days inside our own native code.

---

## 5. What This Means for AI Chip Vendors and Data Centers

Once these root causes and boundaries are laid bare, the strategic roadmap for the AI hardware industry shifts dramatically:

1. **For non-NVIDIA AI chip vendors (especially native non-SIMT architects): step off the endless “clone-the-whole-Python-stack” treadmill**
   Spending 24 months and hundreds of engineers chasing PyTorch / Megatron / DeepSpeed / Ray / vLLM / SGLang releases leaves you permanently six months behind at 20% utilization. Our experience across Enflame L600, T-Head M890P, and MetaX C500 proves a far higher-leverage path: focus your best engineers strictly on the **four entry tickets**—a rock-solid driver, an open kernel compiler, full-speed GEMM and collectives, and passing [HardwareGround’s](/blog/hardwareground/) `hg-verify` gates. InferGround + PostGround immediately turn that silicon into frontier-grade serving and full-parameter post-training capacity.
2. **For data centers and enterprises: buy silicon on physics, not CUDA nostalgia**
   Once both serving and full-pipeline post-training can approach reachable physical limits across both SIMT and non-SIMT chips, hardware procurement returns to pure physics and economics: **how much real HBM bandwidth, effective FLOPS, and Scale-Up fabric do you get per dollar and per watt?** Combined with [Tidal-PostGround and Cross-Cluster Heterogeneous Federation](/blog/postground-architecture-hardware-tidal-compute/), mixed fleets specialize naturally—flagship training chips anchor 24×7 learning while cost-effective high-HBM domestic silicon (`144 GiB` M890P / L600 nodes) serves daytime 700B+ traffic at peak density and powers overnight Remote Rollout, Teacher scoring, and DiLoCo collaboration.

---

## 6. Conclusion: Not Software Magic — Returning Compute to Physics

Returning to the two questions that started this inquiry: why did InferGround and PostGround cross radically different accelerators—including non-SIMT silicon—with almost no structural obstacles, and can we claim they reach physical limits on any AI chip?

The answer now stands as clear as an engineering axiom:

- **Porting felt nearly frictionless** because we isolated 80% of hardware-agnostic systems complexity inside a zero-dependency pure-Rust core, handed the remaining 20% directly to hardware physics via a razor-thin C99 ABI and Hardware-First design, and replaced months of ecosystem waiting with off-device verification and AI-assisted kernel engineering.
- **Can InferGround and PostGround reach physical limits on any AI accelerator?** **Yes—for any AI chip that provides an open kernel compilation path, explicit async memory/stream control, functional GEMM and collectives, and observable hardware counters, InferGround and PostGround can run both inference and full-pipeline post-training reliably and systematically push performance toward that chip’s own Reachable Physical Upper Bound**—a principle already grounded on real silicon across **NVIDIA B200, T-Head M890P, MetaX C500, and non-SIMT Enflame L600**.

This is not universal software magic. It is the natural payoff of abandoning the generic-framework illusion, respecting each chip’s unique laws of physics, and writing engines directly to the metal like hardware drivers. Once bloated middleware stops caging the silicon, every genuinely capable AI accelerator will finally be judged on its real physical power.
