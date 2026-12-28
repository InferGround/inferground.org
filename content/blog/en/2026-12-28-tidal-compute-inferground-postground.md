---
title: "Breaking the Diurnal Compute Bottleneck: Freeing Whole Nodes with InferGround for Cross-Cluster Time-Shared Post-Training on PostGround"
date: 2026-12-28
author: InferGround Team
tags: [Architecture, Tidal Scheduling, InferGround, PostGround, Post-Training]
slug: tidal-compute-inferground-postground
translation: tidal-compute-inferground-postground
summary: "Pure-inference clusters swing between 25% and 80% utilization under diurnal traffic. We break down a two-lever system design: first, reclaim whole nodes at peak with InferGround v2026.12.28; second, pair node-level load-aware tidal scheduling with PostGround's shared-layout, TITO/Partial Rollout, and lossless-packing contracts in the Tidal-PostGround cross-cluster post-training architecture—lifting 100-node 8×B200 utilization from ~48% to ~86%–90%."
featured: true
---

> LLM data centers face an extraordinarily expensive structural waste: pure-inference clusters serving online traffic swing wildly between **25% and 80%** utilization under diurnal demand, dropping as low as **25%** overnight—while on the other side of the organization, algorithm teams are chronically starved of GPUs for post-training.
>
> Solving this cannot rely solely on buying more GPUs or discounting overnight API calls. It requires connecting two things from the systems layer up: **first, using an extreme inference engine (InferGround) to push daytime peak hardware requirements down to physical limits and statically free up whole nodes; second, orchestrating both reclaimed daytime nodes and idle nighttime nodes into post-training via a load-aware, node-level tidal scheduler—and building a practical cross-cluster, time-shared post-training architecture on top of PostGround.**

---

## 1. The Hidden Drain of Pure-Inference Clusters: Paying for Peak, Idling Through Troughs

Every inference data center serving chat, APIs, or coding agents is governed by **diurnal traffic** shaped by human schedules and business cycles:

- **Daytime peak (10:00–20:00)**: Concurrency maxes out and cluster utilization climbs to **70%–80%** (operators rarely push online headroom past 85% to protect TTFT/TPOT SLAs and absorb traffic bursts);
- **Overnight trough (00:00–08:00) and weekends**: Request volume drops off a cliff, and actual cluster utilization frequently falls to **25%–35%**.

The economics behind this pattern are sobering:

1. **Hardware depreciation and power are rigid 24 hours a day**: Regardless of overnight request volume, server depreciation on 8×B200-class nodes, liquid/air-cooled rack leases, baseline idle power, and operations overhead burn every single second. Weighting 75% daytime, 50% shoulder, and 25% overnight load yields an effective 24-hour average utilization of only **45%–52%**—**nearly half of the top-tier compute fleet sits idle**.
2. **Traditional "training-inference separation" magnifies resource mismatch**: Most enterprises and cloud providers physically segregate inference and training clusters—two frameworks, two images, two ops teams. Inference racks sit empty during off-peak hours while teams running SFT, reinforcement learning (RL), and domain fine-tuning wait in GPU queues.
3. **Overnight price discounts only treat the symptom**: Off-peak discounting attracts some offline batch inference, but demand elasticity and price competition cap how much trough it can fill—leaving dozens or hundreds of flagship inference nodes largely underutilized for 8–10 hours every night.

Lifting aggregate data-center utilization from **45%–50%** to **85%–90%+** has only one system-level answer: **let online inference and model post-training coexist tidally inside the same compute pool**. And how much headroom can be unlocked begins with the efficiency of the inference engine itself.

---

## 2. First Lever: Push High-Load Hardware Limits with InferGround to Reclaim Whole Nodes

Industry discussions of training-inference colocation usually fixate on reclaiming idle GPUs at night, overlooking an equally important—and higher-value—source of compute: **the machines wasted during daytime peak by under-optimized inference engines**.

### 1. At Fixed Concurrency and SLA, 30%–50% Higher Per-Node Throughput Cuts Fleet Size by One-Quarter to One-Third

Online inference capacity planning follows a simple formula: while holding per-user output speed above the SLA threshold (e.g., TPOT ≤ 100 ms, or ~≥ 10 tok/s), required node count equals peak aggregate throughput divided by single-node peak throughput.

Following a **"One Model, One Device, One Codebase"** philosophy with a native Rust host and custom CUDA kernels, InferGround aims to push single-node 8×B200 compute, HBM bandwidth, and NVLink interconnects to their attainable physical bounds. On the shipped `InferGround v2026.12.28` release (8×B200, DP8 + EP8, 256-concurrency official single-turn method, same-node measurements):

- **GLM-5.3**: 8,851 tok/s — **1.49×** same-node TensorRT-LLM;
- **Hy4**: 4,268 tok/s — **1.63×** same-node vLLM;
- **Hy4-Flash**: 12,747 tok/s — **1.52×** same-node vLLM;
- **MiMo-V2.6-Flash**: 12,117 tok/s — **1.32×** same-node SGLang (MTP on);
- **GLM-5.3-Flash**: 14,781 tok/s — **1.24×** same-node vLLM;
- **DeepSeek-V4-Pro**: 8,478 tok/s — **1.18×** same-node SGLang;
- **DeepSeek-V4.1-Flash**: 24,799 tok/s (26,787 tok/s with 1214 weights) — **1.12×** same-node DeepInfer.

Under the far more demanding 256-concurrency long multi-turn agent workload—combining prefix caching, L2 host-memory caching, L3 disk caching, frontend prompt tokenize caching (36× faster long-history tokenization), and overlapped grammar masking (-47% constrained tool-call latency)—InferGround likewise maintains high per-node throughput density (e.g., tuned `GLM-5.3` reaches **1.40×** same-node SGLang, and `MiMo-V2.6-Flash` delivers **1.89×** per-user output speed vs same-node SGLang).

### 2. The Compounding Effect of Static Savings + Tidal Release

Consider a **100-node 8×B200** compute center. Suppose a general-purpose open-source inference framework requires all 100 nodes to carry daytime peak at 75%–80% load, while overnight troughs (25%–30% of peak) need roughly 30 nodes—leaving 70 nodes idle.

Switching to InferGround (conservatively assuming a **1.35×** effective high-load throughput gain):

1. **Statically frees a 24/7 "Anchor Pool"**: Serving the exact same daytime peak concurrency and SLA now takes only about **74** 8×B200 nodes—**immediately freeing 26 whole nodes for round-the-clock training!**
2. **Releases a larger overnight "Tidal Elastic Pool"**: When overnight traffic drops to 25%–30% of daytime peak, **20–22** InferGround nodes comfortably cover online demand plus hot headroom—**freeing another 52–54 tidal nodes for 8–10 hours every night!**

Those 26 dedicated round-the-clock nodes are worth far more than their raw FLOPs: as we show below, they act as the **Anchor** for cross-cluster time-shared post-training, ensuring training never stalls when daytime inference demand returns.

---

## 3. Second Lever: Orchestrate Reclaimed and Idle Nodes into Training via a Load-Aware Tidal Scheduler

To hand daytime-saved and overnight-idle nodes over to training **with zero impact on daytime online inference SLAs**, one engineering rule comes first:

> **Stick to node-level time-shared switching; avoid fine-grained same-GPU training/inference colocation.**

The reason is practical: flagship MoE inference (DP8 + EP8, all-to-all NVLink, full-HBM KV pools) and full-parameter post-training are mutually exclusive over HBM capacity, memory bandwidth, and NVLink topology. Packing training and inference onto the same GPU invites memory fragmentation, NVLink contention, and catastrophic p99 TTFT/TPOT tail-latency spikes. **Node-level time-sharing**, by contrast, keeps crisp physical isolation, zero performance compromise, and a clean implementation path.

### 1. Three-Pool Cluster Topology

Partition the compute center's nodes into three logical pools (proportions adjust dynamically as traffic grows):

```text
+-----------------------------------------------------------------------+
|              Global Tidal Scheduling & Routing Control Plane          |
|  [Online Load Balancer (llm-d / K8s Inference Extension / Router)]    |
|  [Tidal Scheduler: Live /metrics Scraping + Diurnal Load Forecast]    |
+-------------------+-------------------------+-------------------------+
                    |                         |                         |
                    v                         v                         v
     +--------------+---------+  +------------+------------+  +---------+--------------+
     |  Base Inference (~22%) |  |  Tidal Elastic (~52%)   |  | Anchor Training (~26%) |
     |  Base Inference Pool   |  |   Tidal Elastic Pool    |  |  Anchor Training Pool  |
     |                        |  |                         |  | (Freed by InferGround) |
     | * 24h InferGround only |  | * Day: InferGround      |  | * 24h PostGround only  |
     | * Night & burst floor  |  | * Night/Low: PostGround |  | * Anchor Learner pool  |
     | * Never preempted      |  | * P0 inference preempt  |  | * Never interrupted    |
     +------------------------+  +-------------------------+  +------------------------+
```

### 2. Five Closed-Loop Steps for Load-Aware, Lossless Switching

`InferGround v2026.12.28` already ships the multi-node telemetry and load-balancing primitives needed here: every server exports per-DP-rank (`engine` label) `num_requests_waiting`, `num_requests_running`, `kv_cache_usage_perc`, and `cache_config_info` at `/metrics`, with **`--metrics-compat vllm` enabled by default** for plug-and-play management by **llm-d router** and **Kubernetes Gateway API Inference Extension** (plus optional `--metrics-compat vllm,sglang`). The tidal scheduler plugs directly into these metrics to close the loop:

1. **Dual-Signal Decisions with Hysteresis (Prediction + Reactive + Hysteresis)**
   - **Scale-down (Inference → Training)**: When live metrics show `sum(num_requests_waiting) == 0` across the online pool and max `kv_cache_usage_perc < 40%` for 10–15 consecutive minutes—and the historical diurnal forecast confirms no rebound within the next hour—the scheduler selects tail-loaded tidal nodes in batches for reclamation;
   - **Scale-up (Training → Inference)**: Uses **proactive forecasting plus reactive preemption**—pre-warming and recalling nodes 15–20 minutes ahead of the daily morning ramp, while immediately triggering **P0 emergency preemption** at any time if online `max(kv_cache_usage_perc) > 75%` or `sum(num_requests_waiting) > 0` persists for 15 seconds;
   - **Warm Standby Cushion**: Always keeps 1–2 Warm Standby nodes with inference weights loaded at the tidal boundary to absorb sudden traffic spikes, paired with a **minimum training lease (e.g., ≥ 45 minutes)** to prevent thrashing near threshold boundaries.

2. **Graceful Drain & Prefix Cache Protection**
   - When a tidal node is selected to switch to training, the scheduler first removes it from the upstream load balancer's (`InferencePool` / `min_router`) active backend list so no new requests arrive;
   - The node finishes all in-flight requests while the scheduler polls `/metrics` until `sum(num_requests_running) == 0` (for long multi-turn agent sessions, the gateway seamlessly steers the next turn to remaining online nodes; paired with L3 shared disk or external cache pools, migration recomputation cost drops sharply);
   - Once drained, the scheduler sends a graceful shutdown signal to InferGround, releasing all GPU HBM and host pinned memory.

3. **Controlled Training Preemption & Second-to-Minute Return to Inference**
   - When peak demand returns and the scheduler sends `Preempt` to a tidal training worker, teardown depends on its post-training role:
     - **RL Rollout / Teacher / RM Workers** (no persistent optimizer state): flush in-progress multi-turn trajectory prefixes via Partial Rollout within 5–10 seconds and release GPUs immediately;
     - **SFT / DPO Elastic Trainers**: finish the current micro-step or optimizer step, trigger an asynchronous host-memory/NVMe checkpoint (typically 20–60 seconds), and exit to free GPUs.

4. **Rapid Inference Restart & Re-Entry**
   - Tidal nodes persist model weights and InferGround's `prepare` artifacts (`--cache-dir`) on local NVMe;
   - Because InferGround is a compile-time-bound **standalone native Rust binary** (no heavy Python environment startup, no JIT compilation jitter), restart only needs weight loading and a brief warm-up before `GET /health` returns `200` and the gateway re-admits the node—keeping total cutback within **1–3 minutes** (and completely invisible to online users thanks to 15-minute proactive forecasting plus 1–2 Warm Standby nodes).

5. **Local NVMe Partitioning & Memory Quota Isolation**
   - Inference L3 disk cache directories (`--kv-disk-cache-dir`) and training checkpoint staging directories use separate quotas so hot system prompts and shared prefixes remain warm on NVMe when nodes rejoin inference the next morning, avoiding full cold starts.

---

## 4. Deep Dive: Can PostGround Post-Training Run Across Clusters and Time Slices?

This is the central technical question—and it is worth answering from first principles.

**Bottom line first: large-scale pre-training is extraordinarily difficult to time-share across clusters, whereas full-pipeline LLM post-training targeted by PostGround (SFT, DPO, RM, online distillation, and especially GRPO/DAPO and multi-turn Agent RL) is not only feasible—it is naturally suited to cross-cluster, time-shared elastic execution.**

### 1. Why Pre-Training Cannot, While Post-Training (Especially PostGround) Can

| Dimension | Large-Scale Pre-Training | PostGround Post-Training (SFT / DPO / RL / Agent RL) |
|---|---|---|
| **Communication Coupling** | Tightly synchronized across thousands of GPUs (TP + PP + DP + EP); microsecond cross-DC latency collapses MFU | **70%–90% of RL / Agent RL compute is Rollout and scoring with zero inter-rollout-node communication**; SFT/DPO has high compute density and supports Elastic DP or low-frequency sync |
| **Preemption Cost** | Losing one node often rolls back an entire thousand-GPU job and reshapes parallelism at massive cost | Rollout workers hold no optimizer state and **join/leave painlessly in seconds**; SFT/DPO runs at smaller single-node scale with fast async step-boundary checkpoints |
| **Single-Node Self-Sufficiency** | A single 8-GPU server cannot hold full training state and must shard models across nodes | PostGround runs full-parameter post-training and high-concurrency Rollout on a single 8×B200 node—**each 8-GPU node is an independent elastic atom** |
| **Time-Window Tolerance** | Requires weeks of continuous, steady-state execution | Individual post-training stages span hours to days, **naturally fitting steady daytime Anchor progress + multi-fold overnight tidal bursts** |

### 2. Four Built-In "Time-Sharing & Cross-Cluster" Properties in PostGround's Architecture

Examining PostGround's design contracts shows that its core architecture already lays the hardest foundations for cross-cluster time-shared training (to be clear: PostGround's core engine is currently in its initial version development phase; the analysis below distinguishes finalized base architectural contracts from the cross-cluster tidal orchestration layer designed on top of them):

1. **C-W Shared Training/Inference Weight Layout (Zero Format Conversion)**: PostGround's trainer and built-in Rollout engine (derived from InferGround's architecture) share an identical checkpoint layout (EP8 + ZeRO-1 DP8 + sharded PLE tables). A tidal 8×B200 node serving InferGround by day and switching to a PostGround Rollout Worker or Trainer by night requires **zero resharding or format conversion**.
2. **C-R Native TITO Protocol + Partial Rollout + 1-Step Asynchrony (Three Keys to Cross-Cluster RL)**:
   - **TITO (Token-In / Token-Out)**: Multi-turn Agent Rollout records exact token IDs, per-token `behavior_logp`, weight version, and routing trace end to end—**sending trajectories back to the Learner over WAN without text decode/re-tokenization and with zero semantic drift**;
   - **Partial Rollout**: When morning peak arrives at an inference center and preempts a tidal Rollout node, a 60K multi-turn agent trajectory on turn 15 is never wasted—the node writes completed turns' TITO state back to the central trajectory queue so another idle center or Anchor Rollout node finishes the remaining turns (paired with R3 routing replay recomputation to keep policy gradients unbiased);
   - **1-Step Async (Bounded Staleness)**: Lets Rollout workers keep sampling with weights one version behind the Learner (`W_{t-1}`) while asynchronously fetching `W_t` in the background, paired with TIS/MIS mismatch correction to completely hide cross-cluster transfer latency.
3. **C-D Mathematically Equivalent Packing & Per-Token `loss_weight` (Strict Gradient Invariance Under Elastic Node Counts)**: Under PostGround's data contract, all loss normalization is folded into per-token `loss_weight` on the data side, with strict isolation across 6 state boundaries. Whether tonight's tidal pool gives SFT/DPO 16 nodes or tomorrow night only 6, adjusting gradient accumulation steps to hold logical Global Batch Size constant yields **mathematically identical gradients—zero curve perturbation as nodes scale up and down**.
4. **Bitwise-Deterministic Resume**: Ensures seamless state continuity across frequent evening scale-out and morning scale-in boundaries, losing no progress and injecting no hidden numerical noise.

---

## 5. Practical System Design: The `Tidal-PostGround` Cross-Cluster Time-Shared Architecture

Building on these properties, we design an end-to-end cross-cluster time-shared post-training architecture covering **RL / Agent RL, Online Policy Distillation (OPD), and full-parameter SFT / DPO**.

### 1. Overall Architecture: Anchor Pool + Multi-Cluster Tidal Workers

```text
                       +---------------------------------------------------+
                       |      Global Orchestration & State Control Plane   |
                       |  * Tidal Control Plane (Cross-DC load & dispatch) |
                       |  * Global TITO Broker  (Prompts / Partial traces) |
                       |  * Weight Registry     (W_t + delta distribution) |
                       +----------+-----------------------+----------------+
                                  |                       |
       (Intra-cluster IB/RoCE)    |                       | (Cross-cluster Ethernet / WAN)
                                  v                       v
  +-------------------------------+---+     +-------------+-------------------------------+
  | Inference Center A (Anchor Pool)  |     |   Inference Center B / C (Remote Clusters)  |
  |                                   |     |                                             |
  | [Anchor Learner Pool - 24h Fixed] |     | [Base Inference Pool - 24h Fixed]           |
  |  * PostGround Learner (updates)   |     |  * InferGround covers local night floor     |
  |  * Authoritative W_t & Optimizer  |     |                                             |
  |  * Deterministic Checkpointing    |     | [Tidal Elastic Pool - Night/Trough Release] |
  |                                   |     |  * Role 1: Remote Rollout Workers (RL)      |
  | [Tidal Pool - Local Night Release]|     |  * Role 2: Teacher / RM Scoring (OPD / RM)  |
  |  * Local Elastic DP (SFT / DPO)   |     |  * Role 3: DiLoCo Sub-Cluster (SFT / DPO)   |
  |  * Or local high-tput Rollouts    |     |                                             |
  +-----------------------------------+     +---------------------------------------------+
```

### 2. Three Time-Shared Operating Modes Matched to Post-Training Stage

Because communication profiles differ sharply across post-training stages, the architecture avoids one-size-fits-all scheduling and automatically matches each workload to its ideal mode:

#### Mode 1: Cross-Cluster Async RL / Multi-Turn Agent RL (Primary Workhorse — Runs Over Commodity Cross-DC Ethernet)

This mode delivers the highest return with the lowest cross-cluster network demand:

1. **Role Separation**:
   - **Anchor Learner (Dedicated Training Pool, 10%–20% of total compute)**: Deployed on the high-speed-interconnect Anchor nodes in Inference Center A (the nodes statically freed by InferGround), continuously consuming trajectories 24/7, running forward/backward passes, and emitting authoritative weight versions `W_0 → W_1 → ... → W_t`;
   - **Remote Rollout & Reward Workers (Cross-Cluster Tidal Pool, 80%–90% of total compute)**: Spread across Centers A, B, C, or multiple business lines with offset peak hours. Whenever any tidal 8×B200 node drains idle, it starts a PostGround Rollout worker, registers with the Global TITO Broker, pulls prompts, and executes multi-turn generation against code sandboxes and tool environments.
2. **Lightweight Cross-Cluster Weight Distribution (Overcoming WAN Bandwidth Limits)**:
   - Rather than shipping full BF16 weights (hundreds of GB) every step, whenever the Learner produces `W_t`:
     - **Option 1 (Compressed Delta Distribution)**: Compute adjacent weight deltas `ΔW = W_t - W_{t-1}` (under RL's tiny learning rates, `ΔW` is highly sparse with narrow dynamic range; low-bit quantization + zstd shrinks payloads to **1/10–1/20** of full size), push once to each inference center's Edge Cache / object store, and broadcast locally over intra-cluster high-speed fabrics to all tidal Rollout nodes;
     - **Option 2 (1-Step Async Latency Hiding)**: Rollout workers keep sampling at full speed on `W_{t-1}` while a background thread fetches and applies `W_t` in place (leveraging PostGround's pointer-stable in-place weight update so CUDA Graphs never rebuild), hiding synchronization latency completely behind long multi-turn generation.
3. **Painless Preemption & Cross-Center Trajectory Relay**:
   - When morning peak hits Center B and the tidal scheduler recalls its Rollout nodes, each worker stops pulling new prompts and serializes in-flight multi-turn sessions back to the Broker via **TITO Partial Rollout** within 5 seconds;
   - If Center C is still off-peak (offset business cycles or time zones), Center C's tidal nodes immediately pick up and finish the remaining turns; if every external tidal pool is busy during daytime peak, the Anchor pool smoothly shifts into lightweight colocated Rollout + Learner alternation so training never halts, then snaps back to multi-fold throughput as soon as evening arrives.
4. **Policy-Drift Guardrails**:
   - Enforce a maximum version-lag window (e.g., `Δv ≤ 1` or `≤ 2`), discarding stale trajectories or routing them only to offline analysis; all in-window trajectories pass through **TIS / MIS importance-sampling correction + R3 routing replay**, preserving convergence parity with single-cluster synchronous RL.

#### Mode 2: Online Policy Distillation (OPD) & Bulk Reward Model (RM) Scoring (Naturally Zero-Communication Decoupled)

- **Online Distillation**: Teacher inference (exact token-in scoring returning top-k or target-token logprobs) is purely forward computation. Overnight tidal nodes across any center can run InferGround / PostGround Teacher services to compute Teacher logprobs over massive SFT or RL corpora and write them to shared dataset storage, while Student training on Anchor or local tidal nodes consumes them independently—**zero cross-cluster gradient communication and near-linear scaling**.

#### Mode 3: Full-Parameter SFT / DPO via Intra-Cluster Elastic DP and Cross-Cluster DiLoCo

For pure forward/backward SFT and DPO without Rollout stages, we split into two tiers:

1. **Within One Compute Center (Same IB / RoCE Fabric) — Elastic Data Parallelism (Elastic DP)**:
   - Daytime runs steadily on the Anchor pool (e.g., 4–8 nodes of 8×B200); once local tidal nodes free up at night, the scheduler scales out at the next **optimizer step boundary** to 16–32 nodes and automatically recalculates per-node gradient accumulation steps via `grad_accum ∝ 1/K` to preserve logical Global Batch Size;
   - Backed by PostGround's **C-D per-token `loss_weight` normalization** and **bitwise-deterministic resume**, scaling 4× up at night and 1× back down in the morning traces a mathematically identical optimization trajectory.
2. **Across Multiple Compute Centers (WAN / Commodity Ethernet) — Two-Loop DiLoCo Time-Shared Synchronization**:
   - When pooling overnight idle nodes across independent inference centers for one large-batch SFT/DPO run, never run per-step cross-DC All-Reduce. Instead, adopt **DiLoCo (Distributed Low-Communication)** outer-loop synchronization:
     - Each center's local sub-cluster (e.g., 16 nodes in Center A, 16 nodes in Center B) starts from the same global weights `W_global` and runs `H` inner-loop AdamW steps independently over its local high-speed fabric (e.g., `H = 50–200` steps, taking ~15–30 minutes);
     - Every `H` steps, each center uploads a single pseudo-gradient `ΔW_i = W_global - W_local_i` to the Anchor aggregator (**50–200×** lower communication frequency than standard DP), which applies an outer-loop Nesterov momentum update to produce and distribute the new `W_global`;
     - If a center needs to reclaim inference GPUs early in the morning, it simply commits its completed inner-loop segment (weighted by step count or aligned to the nearest sync point) and exits cleanly without stalling other centers.

### 3. Explicit Boundaries: Where Cross-Cluster Time-Sharing Does Not Fit

Engineering restraint matters just as much as ambition. The following workloads fall explicitly outside this architecture's scope:

- **Ultra-large dense training requiring cross-node model parallelism (cross-node TP / PP)**: Depends on ultra-low-latency, non-blocking intra-fabric IB/RoCE and is unsuitable for cross-center time-sharing;
- **Strictly synchronous zero-staleness (`Δv = 0`) online RL**: If an experiment mandates every trajectory come from the exact current weight version, restrict it to intra-center Elastic tidal colocation rather than high-latency WAN;
- **Fragmented idle windows shorter than 20 minutes**: Switching and warm-up overhead dominates; the scheduler's minimum lease and hysteresis thresholds should filter these out to avoid unproductive churn.

---

## 6. Hard Numbers: Utilization Leap on a 100-Node 8×B200 Compute Center

Returning to our **100-node 8×B200** benchmark model (12 hours peak at 100% peak load, 4 hours shoulder at 55% load, 8 hours overnight trough at 25% load; InferGround conservatively modeled at **1.35×** effective high-load throughput over general open-source engines; 5% aggregate tidal switching overhead deducted):

| Setup | Daytime Peak Inference Nodes | 24/7 Dedicated Training Nodes | Overnight Reclaimed Tidal Nodes | 24h Effective Inference Share | 24h Effective Training Share | **24h Aggregate Utilization** |
|---|---:|---:|---:|---:|---:|---:|
| **1. Traditional Pure-Inference Center** (general OSS engine, no sharing) | 100 nodes (75%–80% load) | 0 nodes | 0 nodes (~70 idle at night) | ~48% | 0% | **~48%** |
| **2. InferGround Only** (no tidal scheduling) | 74 nodes | 26 nodes (statically carved out) | 0 nodes (~52 still idle at night) | ~36% | 26% (if carved out) | **~62%** |
| **3. InferGround + Tidal Scheduler + Tidal-PostGround** | 74 nodes (22 Base + 52 Tidal) | **26 nodes (Anchor Pool)** | **52 nodes (8–10h continuous)** | ~36% | **~50%–54%** | **~86%–90%** |

Translated into tangible asset return:

> **Without spending an extra dollar on hardware—and while 100% protecting daytime peak online inference SLAs**—this combination unlocks the equivalent of **~45–50 additional 8×B200 nodes (~360–400 B200 GPUs) of dedicated 24/7 post-training capacity** out of the exact same 100-node compute center, enough to continuously power SFT, DPO, and multi-turn Agent RL across multiple flagship and domain-specific models.

---

## 7. Phased Rollout Roadmap

To keep engineering risk controlled, we recommend a three-phase rollout:

1. **Phase 1 (Single-Center Node-Level Tidal Loop)**:
   - Migrate online inference to **InferGround**, integrating its default `vllm:*`-compatible per-rank `/metrics` with **llm-d / Kubernetes Gateway API Inference Extension**;
   - Deploy the three-pool partition (Base Inference + Tidal Elastic + Anchor Training) and automated Drain/Preempt controller;
   - Put overnight reclaimed nodes to work first on intra-center offline batch inference, Teacher/RM scoring, and local PostGround Elastic SFT/DPO.
2. **Phase 2 (Cross-Cluster Async RL Federation)**:
   - Designate the Anchor Training Pool as the **Anchor Learner** and stand up the global trajectory Broker plus delta weight distribution tree built on PostGround's **C-R TITO protocol**;
   - Enroll overnight tidal 8×B200 nodes across multiple data centers and business lines as **Remote Rollout Workers**, enabling Partial Rollout preemption handoff and 1-step async TIS/MIS correction.
3. **Phase 3 (Cross-Center Full-Pipeline & Follow-the-Trough Relay)**:
   - Enable **DiLoCo two-loop outer synchronization** for cross-center large-batch SFT/DPO;
   - Combine offset diurnal curves across business lines and time zones to operate a **24-hour cross-region post-training fabric that automatically follows off-peak compute**.

---

## Closing Thoughts

Competition in AI infrastructure is shifting from "who bought the most GPUs" to **"who extracts both the physical limit per watt and the full time-domain utilization of every GPU clock cycle."**

- **Spatial dimension (per-GPU / per-node limit)**: InferGround pushes high-load single-node inference toward hardware bounds, shrinking the baseline fleet required for online peak;
- **Temporal dimension (diurnal valley filling)**: Node-level tidal scheduling driven by granular `/metrics` eliminates the overnight compute black hole caused by 25%–80% traffic swings;
- **Paradigm dimension (unified training-inference loop)**: PostGround weaves fragmented, cross-cluster tidal compute back into a high-value, continuously evolving post-training fabric through shared weight layouts, mathematically lossless packing, and native TITO async RL.

When an inference center stops idling quietly through the night—serving hundreds of millions of requests by day and automatically running reinforcement learning for the next stronger generation of models by night—an AI data center finally transforms from an expensive server room into a self-evolving compute engine.
