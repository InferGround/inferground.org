---
title: "In Defense of DeepInfer: Respect Frontline Systems Engineering, Reject Apples-to-Oranges Benchmarks and Clickbait Claims"
date: 2026-12-28
order: 4
author: InferGround Team
tags: [Benchmarking, Engineering Integrity, DeepInfer, Systems Engineering]
slug: benchmark-integrity-in-defense-of-deepinfer
translation: benchmark-integrity-in-defense-of-deepinfer
summary: "Backed by InferGround's same-node 8×B200 head-to-head runs against DeepInfer (1.10×–1.12×) and a line-by-line check of Evolving Infra (5.5 TB RDMA RAM vs 48 NVMe SSDs + a 5 s SLO cliff) and RSInfer (arXiv:2612.05815 Table S8 steady-state decode +2.9%–+11.5%, built on kernels.deepinfer), we make the case for fair benchmarking and respect for fellow systems engineers."
featured: true
---

> Browsing recent posts from **NeuralTalk**, I noticed a string of headlines built around "crushing DeepInfer"—such as *"Crushing DeepInfer at High Concurrency? TTFT < 5 s, Per-User TPS > 160, Evolving Infra Boosts Goodput 3.1× to 8,921 tok/s/GPU!"* (2026-12-11) and *"Agent Throughput Up to 31.8% Ahead of DeepInfer! RSI-Native Inference Engine RSInfer: Universal Hot-Swap Substrate and Specialized Performance Branches"* (2026-12-09).
>
> After reading both articles and checking the underlying primary papers, I think it is time to speak up plainly in DeepInfer's defense.
>
> **We strongly disagree with the irresponsible practice of disparaging DeepInfer under mismatched test conditions and trumpeting "massive wins" or "3× blowouts."** From our own frontline experience squeezing hardware limits layer by layer on InferGround: **DeepInfer's low-level optimization for its target model (`DeepSeek-V4.1-Flash`) and hardware is rock-solid—even pulling out every stop, we only beat it by around 10%. DeepInfer's engineering deserves real respect from peers: near the silicon's physical ceiling, any claim of beating DeepInfer "by a huge margin" almost certainly hides mismatched test conditions.**

---

## 1. Why DeepInfer's Engineering Deserves Respect

In AI infrastructure, you do not judge a competitor by reading clickbait headlines. You run head-to-head on **the exact same machine, the exact same weights, and the exact same workload**, and then measure both numbers against the hardware's physical upper bound.

DeepSeek's open-source **DeepInfer** is a model-specialized inference engine built for large-scale cloud serving. On `DeepSeek-V4.1-Flash`, it executes deep, targeted engineering across high-performance kernels, wide-EP distribution, speculative decoding (DSpark), and bounded SWA replay.

When building **InferGround**, we poured immense engineering effort into `DeepSeek-V4.1-Flash`—compile-time model×device specialization, lean Rust scheduling, custom SM100 fused kernels, and exact VRAM layout tuning—pushing single-node 8×B200 throughput on the official single-turn method (DP8 + EP8, 256 concurrency, 8K input / 1K output, prefix cache off) to **93%–98%** of our estimated attainable bound.

And even pushed right up against the currently attainable ceiling, how did InferGround measure against a tuned same-node **DeepInfer**?

- `InferGround v2026.12.21` (Node A same-node run): InferGround **24,482 tok/s** vs DeepInfer — ratio **1.10×**;
- `InferGround v2026.12.28` (Node A bilateral re-run within two days): InferGround **24,799 tok/s** vs DeepInfer **22,120 tok/s** — ratio **1.12×**.

**In short: after wringing out nearly every reachable drop of 8×B200 headroom, our lead over DeepInfer is roughly 10%.**

Every systems engineer knows what that means: once a peer is already running near 85%–90% of the hardware's attainable bound, every additional **5%–10%** under fair, matched conditions is hard-won ground. Physics does not bend for branding—HBM bandwidth, Tensor Core throughput, NVLink fabric, and power walls do not magically double under a new name. **Under fair conditions, there is no such thing as "3× crushing DeepInfer" or "beating its core compute by 30%+."**

---

## 2. Case by Case: How "3.1× Goodput" and "+31.8% Ahead" Were Actually Manufactured

Lay the original articles and primary papers side by side, and the mechanism is immediately clear: neither case beats DeepInfer's core compute/kernels under fair conditions. Both rely on **mismatched setups and metric amplification**.

### Case 1: *"Crushing DeepInfer at High Concurrency? ... Evolving Infra Boosts Goodput 3.1×"* (2026-12-11)

The headline splashes "crushing DeepInfer at high concurrency" and "3.1× goodput," yet the test setup disclosed inside the article shows the gap had almost nothing to do with "the inference engine running 3× faster":

1. **The core apples-to-oranges swap: 5.5 TB RDMA RAM pool vs 48 NVMe SSDs**
   DeepSeek's official DeepInfer deployment docs state plainly that **the full KV-cache management and load-balancing components of DeepSeek's production fleet are not all open-sourced**. In this comparison, DeepInfer was configured as a **disk-backed deployment over 48 NVMe SSDs**, whereas Evolving Infra ran a 12-node **5.5 TB host RAM + GPUDirect RDMA cross-node shared L2 pool** achieving "zero eviction" during the test window.
   Pitting a **5.5 TB RDMA cross-node memory pool** against a **disk-backed open-source baseline missing its production cache-management tier** crosses orders of magnitude in storage latency and bandwidth—how could that ever be spun as "crushing DeepInfer"?
2. **Hard SLO cliff amplification**
   Even with RAM pitted against SSDs, the article itself admits that **peak raw output throughput differed by only 17.3%–18.4%**.
   Where did "3.10×" come from? A hard `TTFT < 5 s` SLO cutoff: disk-backed DeepInfer averaged **5.48 s** TTFT—just barely outside the 5-second cliff—causing more than half of requests to fail the gate (SLO attainment plunged to **46.4%**), while the RAM-backed setup hit **0.97 s** (**97.9%** attainment). Divide the two, and an 18% raw output gap gets artificially inflated into a **"3.1× blowout"** headline.
3. **No matched storage medium, capacity, or third-party reproduction**
   By the end of the post, even the article has to add a disclaimer: cache media and capacities differ, DeepSeek has not open-sourced its full production KV management and load balancer, and all numbers are vendor self-benchmarks. Knowing full well the comparison is mismatched while screaming "crushing DeepInfer at high concurrency" in the title is click-driven reporting at the expense of engineering truth.

### Case 2: *"Agent Throughput Up to 31.8% Ahead of DeepInfer! ... RSInfer"* (2026-12-09)

This post covers `RSInfer` (`arXiv:2612.05815`), headlining "Agent throughput up to 31.8% ahead of DeepInfer!" and concluding it "comprehensively outperforms hand-tuned production engines." Opening `arXiv:2612.05815` itself—especially Appendix **Table S8**—tells a very different story:

1. **On steady-state compute itself, the paper's own numbers vindicate DeepInfer**
   Look at Appendix Table S8 (Steady-State YoCo Decode Sweep, `D = 4 ~ 256`) and the 131K fixed-context prefill runs:
   - In pure steady-state decode, RSInfer is only **`+2.9%` to `+11.5%`** faster than DeepInfer (at `D = 32`, just **`+6.9%`**: 1.932 vs 1.807 k tok/s/GPU);
   - On 131K prefill, the moment open-source DeepInfer's default loopback-RDMA Engram lookup is switched to normal local host-memory reads (labeled `DI+` in the paper), RSInfer's lead narrows immediately to **`+2.3%` to `+9.9%`**.
   **Look closely at that range: `+2.3% ~ +11.5%` (mostly within ~10% at mid-to-high concurrency)—matching InferGround's own 8×B200 observations almost to the point!** That proves DeepInfer's low-level compute optimization is exceptionally strong, with no "30%+ blowout" anywhere in sight.
2. **Where did the headline "+31.8%" actually come from?**
   Open-source DeepInfer was built for wide-EP cloud clusters (defaulting Engram to loopback RDMA) and omits DeepSeek's production multi-turn prefix cache and agent scheduling layer. The paper shrank the topology down to **4 GPUs (DP4 + EP4)** and bolted an author-written C++ radix adapter onto DeepInfer as a baseline—so the reported `19.0%–31.8%` compares a 4-GPU local prefix scheduler and cross-rank prefill pacing layer against an off-target topology with a bolted-on adapter.
3. **One telling detail**
   The paper's own component inventory explicitly lists what is registered in RSInfer's kernel directory: **`kernels.{dsv4,tilelang,deepinfer}`**. Underneath, the system stands squarely on the shoulders of **DeepInfer's own open-source kernels**—only to be repackaged in secondary commentary as "comprehensively beating hand-tuned production engine DeepInfer by 31.8%."

---

## 3. Why Irresponsible "Blowout Benchmarks" Harm the Whole Industry

To be clear, our criticism is not aimed at the intrinsic value of research exploring dynamic PD, shared L2 caches, or safe hot-reloading—each of those systems directions has real merit. What we firmly oppose is **manufacturing sensational ratios from mismatched setups and belittling serious open-source production engines for clicks**:

1. **It misleads frontline engineers and compute buyers**
   Most engineering leads and data-center operators do not have time to comb through arXiv appendices and GitHub commits. Reading "3.1× over DeepInfer" or "+31.8% ahead" makes it easy to assume swapping engines slashes cluster costs by two-thirds—only to discover after procurement and deployment that the 3× gap lived inside a 5.5 TB RDMA RAM pool and a 5-second cliff.
2. **It punishes teams willing to open-source real production infrastructure**
   DeepSeek releasing DeepInfer under Apache-2.0—while candidly documenting which production components remain closed—is a major contribution to open AI infrastructure. If any team that open-sources a real engine gets turned into a punching bag via SSD setups, shrunk off-target topologies, and makeshift adapters for "3× crushed" headlines, it chills the very engineers doing the hardest systems work.
3. **It destroys honest performance attribution**
   Engineering progress demands clean attribution: how much gain came from **swapping SSDs for 5.5 TB of RAM**, how much from **adding peripheral prefix caching and routing**, and how much from **better kernels and hardware utilization**? Mixing all variables into one pot and slapping "X× blowout" on top adds noise while doing nothing to push the field closer to physical bounds.

---

## 4. Practicing What We Preach: InferGround's Hard Rules for Comparisons

Criticizing sloppy comparisons only carries weight if **we hold ourselves to the exact same scrutiny**.

At InferGround, we treat SGLang, vLLM, TensorRT-LLM, and DeepInfer as **fellow travellers** exploring the same physical limits. To avoid making the same mistakes, we enforce these hard rules across all comparisons:

1. **Strict matched-condition testing**: same machine, same weights, same client and request trace, same parallelism, and matched cache medium and host-memory quota;
2. **Tune both sides honestly—no strawmen**: always enable workload-appropriate tuning for reference engines rather than inflating ratios against defaults or mismatched configs;
3. **No cherry-picking metrics**: publish per-user output speed and tail latency (TTFT / TPOT) alongside aggregate throughput, and document in plain text on the README wherever a peer wins (for example, our `v2026.12.28` README states openly that `GLM-5.3-Flash` trails vLLM on two mixed loads and `DeepSeek-V4.1-Flash` long-agent per-user speed is 0.65× SGLang);
4. **Proactively withdraw and correct past numbers whenever a flaw is found**: right in **`InferGround v2026.12.28`**, our own release audit flagged several earlier mixed-load and agent ratios whose conditions were not strict enough. We placed a prominent **`Corrections`** section in both `CHANGELOG.md` and `README`, **proactively withdrawing and re-measuring 5 inflated or mismatched historical ratios**:
   - Earlier `GLM-5.3` mixed-load runs had reported `4.52×–6.27×` vs SGLang because SGLang ran without `prefill delayer` using its official single-turn config—we withdrew it, re-measured on the same node against SGLang 0.5.23 with `prefill delayer`, and corrected it to **`1.63×–1.93×`**;
   - Earlier `DeepSeek-V4-Pro` agent runs reported `1.26×` vs SGLang with unequal host cache sizes (InferGround 512 GiB vs SGLang ~160 GB, favoring us)—we **withdrew** the ratio outright pending equal-capacity re-measurement;
   - Earlier `GLM-5.3` agent runs reported `1.37×` vs SGLang, where SGLang was still cold-compiling kernels during the first 4 minutes of the window, violating our own rules—we invalidated the run and re-measured at equal 1,536 GiB host cache over a 30-minute window: **`1.14×`** default (**`1.40×`** tuned);
   - We simultaneously withdrew earlier `Hy4` and `DeepSeek-V4.1-Flash` mixed-load ratios measured against under-tuned SGLang.

We would rather pull down flattering numbers we already published and re-measure from scratch than ever score cheap points against a peer under mismatched conditions—that is the minimum respect owed to the word "benchmark."

---

## Closing Thoughts

Near the silicon's physical ceiling, every real point of throughput is carved out line by line against the microarchitecture.

DeepInfer has built an exceptionally solid foundation on its target model and hardware; pulling ~10% ahead under fair, matched conditions is already hard-won work. **Respecting DeepInfer—and respecting every peer team grinding away on SGLang, vLLM, and TensorRT-LLM—while rejecting apples-to-oranges "blowout" hype is how AI infrastructure trades noisy bubbles for real progress toward physical limits.**
