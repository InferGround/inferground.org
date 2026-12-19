"""Structured bilingual data for inferground.org.

All numbers, model configurations, and footnotes are sourced directly from the
InferGround repository (release 2026.12.14, 8x NVIDIA B200).
"""

SITE_URL = "https://inferground.org"
GITHUB_REPO = "https://github.com/InferGround/inferground"
HARDWAREGROUND_REPO = "https://github.com/InferGround/hardwareground"
CONTACT_EMAIL = "bd@inferground.org"
DEVICE_ISSUE_URL = (
    f"{GITHUB_REPO}/issues/new"
    "?title=Call+for+Devices%3A+%5BDevice+Model%5D"
    "&body=Device+model%2C+devices+per+node%2C+interconnect%3A%0A"
    "Vendor+software+stack+%26+version%3A%0A"
    "Target+models%3A%0A"
    "Test+access+you+can+offer%3A"
)
DEVICE_MAILTO_URL = f"mailto:{CONTACT_EMAIL}?subject=InferGround%20Call%20for%20Devices"
RELEASE_VERSION = "2026.12.14"
FIRST_RELEASE = "2026.12.7"

# Benchmark rows: 8x B200, official method (512 reqs, 8K in / 1K out, 256 concurrency, TPOT <= 100ms)
BOUNDS_DATA = [
    {
        "id": "glm53",
        "model": "GLM-5.3",
        "prev_tps": 7304,
        "curr_tps": 8558,
        "delta": "+17.2%",
        "attainable_en": "Not recomputed¹",
        "attainable_zh": "未重算¹",
        "attainable_share_en": "—",
        "attainable_share_zh": "—",
        "attainable_bar_pct": None,
        "theoretical_tps": 18100,
        "measured_pct_of_theory": round(8558 / 18100 * 100, 1),
        "prev_pct_of_theory": round(7304 / 18100 * 100, 1),
        "node": "B",
        "perf_url": f"{GITHUB_REPO}/blob/main/models/glm53/b200x8/PERFORMANCE-v2026.12.14.md",
        "peers": [
            {"name": "TensorRT-LLM", "tps": 6176, "ratio": "1.39×"},
            {"name": "SGLang", "tps": 4892, "ratio": "1.75×"},
            {"name": "vLLM", "tps": 4820, "ratio": "1.78×"},
        ],
    },
    {
        "id": "dsv4pro",
        "model": "DeepSeek-V4-Pro",
        "prev_tps": 8460,
        "curr_tps": 8494,
        "delta": "+0.4%",
        "attainable_en": "8,560–8,890",
        "attainable_zh": "8,560–8,890",
        "attainable_share_en": "95–99%",
        "attainable_share_zh": "95%–99%",
        "attainable_bar_pct": round(8725 / 16700 * 100, 1),
        "theoretical_tps": 16700,
        "measured_pct_of_theory": round(8494 / 16700 * 100, 1),
        "prev_pct_of_theory": round(8460 / 16700 * 100, 1),
        "node": "A",
        "perf_url": f"{GITHUB_REPO}/blob/main/models/dsv4/b200x8/PERFORMANCE-v2026.12.14.md",
        "peers": [
            {"name": "SGLang⁵", "tps": 7474, "ratio": "1.14×"},
        ],
    },
    {
        "id": "dsv41f",
        "model": "DeepSeek-V4.1-Flash",
        "prev_tps": 23888,
        "curr_tps": 24255,
        "delta": "+1.5%",
        "attainable_en": "24,460–25,750⁴",
        "attainable_zh": "24,460–25,750⁴",
        "attainable_share_en": "93–98% (12.7)",
        "attainable_share_zh": "93%–98% (12.7)",
        "attainable_bar_pct": round(25105 / 81000 * 100, 1),
        "theoretical_tps": 81000,
        "measured_pct_of_theory": round(24255 / 81000 * 100, 1),
        "prev_pct_of_theory": round(23888 / 81000 * 100, 1),
        "node": "A",
        "perf_url": f"{GITHUB_REPO}/blob/main/models/dsv41f/b200x8/PERFORMANCE-v2026.12.14.md",
        "peers": [
            {"name": "DeepInfer", "tps": 22348, "ratio": "1.09×"},
        ],
    },
    {
        "id": "hy4",
        "model": "Hy4",
        "prev_tps": 3680,
        "curr_tps": 4285,
        "delta": "+16.4%",
        "attainable_en": "5,060–5,200 (neutral)²",
        "attainable_zh": "5,060–5,200（中性）²",
        "attainable_share_en": "82–85%",
        "attainable_share_zh": "82%–85%",
        "attainable_bar_pct": round(5130 / 15859 * 100, 1),
        "theoretical_tps": 15859,
        "measured_pct_of_theory": round(4285 / 15859 * 100, 1),
        "prev_pct_of_theory": round(3680 / 15859 * 100, 1),
        "node": "A",
        "perf_url": f"{GITHUB_REPO}/blob/main/models/hy4/b200x8/PERFORMANCE-v2026.12.14.md",
        "peers": [
            {"name": "vLLM⁶", "tps": 2613, "ratio": "1.64×"},
            {"name": "SGLang⁶", "tps": 2231, "ratio": "1.92×"},
        ],
    },
]

HANDBOOK_CHAPTERS = [
    {
        "file": "README.md",
        "slug": "",
        "num": "00",
        "short_en": "Handbook Overview",
        "short_zh": "手册总览与导航",
    },
    {
        "file": "01-foundations.md",
        "slug": "01-foundations",
        "num": "01",
        "short_en": "Foundations & Roofline",
        "short_zh": "底层基础与 Roofline",
    },
    {
        "file": "02-models-architecture.md",
        "slug": "02-models-architecture",
        "num": "02",
        "short_en": "Model Architectures",
        "short_zh": "四大模型架构与数据流",
    },
    {
        "file": "03-operators-reference.md",
        "slug": "03-operators-reference",
        "num": "03",
        "short_en": "24 Operators Reference",
        "short_zh": "24 组原语与算子精讲",
    },
    {
        "file": "04-abi-verification-and-debugging.md",
        "slug": "04-abi-verification-and-debugging",
        "num": "04",
        "short_en": "ABI, 3 Gates & Debugging",
        "short_zh": "ABI 接入、三道门与排错",
    },
]

MODELS_MATRIX = [
    {
        "name": "GLM-5.3",
        "modality_en": "Text",
        "modality_zh": "文本",
        "build_cmd": "./build.sh --model glm53 --hw b200x8",
        "layout": "DP8 + EP8",
        "context": "1,048,576",
        "spec_decode": "MTP",
        "status_en": "Active",
        "status_zh": "维护中",
        "guide_url": f"{GITHUB_REPO}/blob/main/docs/en/quickstart-glm53.md",
        "perf_url": f"{GITHUB_REPO}/blob/main/models/glm53/b200x8/PERFORMANCE-v2026.12.14.md",
    },
    {
        "name": "DeepSeek-V4-Pro",
        "modality_en": "Text",
        "modality_zh": "文本",
        "build_cmd": "./build.sh --model dsv4pro --hw b200x8",
        "layout": "DP8 + EP8",
        "context": "1,048,576",
        "spec_decode": "MTP",
        "status_en": "Active",
        "status_zh": "维护中",
        "guide_url": f"{GITHUB_REPO}/blob/main/docs/en/quickstart-dsv4pro.md",
        "perf_url": f"{GITHUB_REPO}/blob/main/models/dsv4/b200x8/PERFORMANCE-v2026.12.14.md",
    },
    {
        "name": "DeepSeek-V4.1-Flash",
        "modality_en": "Text + Vision",
        "modality_zh": "文本 + 图像",
        "build_cmd": "./build.sh --model dsv41f --hw b200x8",
        "layout": "DP8 + EP8",
        "context": "1,048,576",
        "spec_decode": "DSpark",
        "status_en": "Active",
        "status_zh": "维护中",
        "guide_url": f"{GITHUB_REPO}/blob/main/docs/en/quickstart-dsv41f.md",
        "perf_url": f"{GITHUB_REPO}/blob/main/models/dsv41f/b200x8/PERFORMANCE-v2026.12.14.md",
    },
    {
        "name": "Hy4",
        "modality_en": "Text + Vision",
        "modality_zh": "文本 + 图像",
        "build_cmd": "./build.sh --model hy4 --hw b200x8",
        "layout": "DP8 + EP8",
        "context": "900,086",
        "spec_decode": "DFly2",
        "status_en": "Active",
        "status_zh": "维护中",
        "guide_url": f"{GITHUB_REPO}/blob/main/docs/en/quickstart-hy4.md",
        "perf_url": f"{GITHUB_REPO}/blob/main/models/hy4/b200x8/PERFORMANCE-v2026.12.14.md",
    },
    {
        "name": "MiniMax-H3",
        "modality_en": "Video + Audio",
        "modality_zh": "有声视频",
        "build_cmd": "./build.sh --model mxh3 --hw b200x8",
        "layout": "8× GPU / job",
        "context": "t2va / fl2va / ref2va",
        "spec_decode": "—",
        "status_en": "Active (New)",
        "status_zh": "维护中（新增）",
        "guide_url": f"{GITHUB_REPO}/blob/main/docs/en/quickstart-mxh3.md",
        "perf_url": f"{GITHUB_REPO}/blob/main/models/mxh3/b200x8/PERFORMANCE-v2026.12.14.md",
    },
]

COPY = {
    "en": {
        "lang_code": "en",
        "lang_name": "English",
        "alt_lang_label": "简体中文",
        "site_title": "InferGround — Exploring the physical limits of inference",
        "site_desc": "An LLM and video inference engine written in Rust and CUDA for single-node NVIDIA Blackwell servers. One model, one device, one codebase.",
        "nav": {
            "home": "Overview",
            "devices": "Call for Devices",
            "hg": "HardwareGround",
            "hg_overview": "Project Overview",
            "hg_overview_desc": "Open-source C99 operator contract & certification",
            "hg_handbook": "Partner Handbook",
            "hg_handbook_desc": "5 chapters: Roofline, 4 models, 24 operators & 3 gates",
            "hg_repo": "GitHub Repository",
            "benchmarks": "Benchmarks",
            "architecture": "Architecture",
            "models": "Models",
            "blog": "Blog",
            "github": "GitHub",
        },
        "hero": {
            "badge": f"RELEASE {RELEASE_VERSION} · 8× NVIDIA B200 · SEEKING TEST HARDWARE · APACHE 2.0",
            "title_line1": "Exploring the physical",
            "title_line2": "limits of inference.",
            "subtitle": (
                "InferGround is an open-source inference engine written in Rust and CUDA for single-node "
                "data-centre servers. Every model × device combination is its own codebase, compiled into "
                "a single zero-flag binary—and we are actively seeking new accelerator hardware to push to its physical limit."
            ),
            "cta_devices": "Call for Devices",
            "cta_blog": "Read the Blog",
            "cta_quickstart": "Quick Start",
            "cta_github": "GitHub",
            "metrics": [
                {"value": "O(1)", "label": "Optimization regression scope"},
                {"value": "24,255", "unit": "tok/s", "label": "DeepSeek-V4.1-Flash on 8× B200"},
                {"value": "1 Binary", "label": "Rust + native stack, no Python"},
                {"value": "Open Call", "label": "Seeking new accelerators to benchmark"},
            ],
        },
        "call_devices": {
            "eyebrow": "01 / CALL FOR TEST HARDWARE",
            "badge": "ACTIVELY SEEKING ACCELERATORS",
            "title": "Have a data-centre accelerator? Let’s take it to its physical limit.",
            "subtitle": (
                "First releases run on 8× NVIDIA B200, but InferGround’s device-free Rust serving layer is built "
                "for any data-centre chip. If you are a hardware vendor, cloud provider, or cluster operator with "
                "GPUs, NPUs, or ASICs InferGround does not yet support, we want to work with you."
            ),
            "pillars": [
                {
                    "title": "Vendor-native stack only",
                    "body": "No third-party inference framework or Python runtime to port—only your runtime, kernel compiler, and collectives.",
                },
                {
                    "title": "Zero-boilerplate serving layer",
                    "body": "Inherit OpenAI/Anthropic APIs, structured output, 3-tier KV cache, and the full testkit suite out of the box.",
                },
                {
                    "title": "Same transparent yardstick",
                    "body": "We optimize side by side and publish reproducible throughput alongside attainable and theoretical hardware bounds.",
                },
            ],
            "checklist_title": "WHAT TO INCLUDE WHEN REACHING OUT",
            "checklist": [
                {"num": "01", "label": "Hardware spec", "detail": "Device model, accelerators per node, and interconnect topology"},
                {"num": "02", "label": "Software stack", "detail": "Vendor driver, runtime, kernel compiler, and collective library versions"},
                {"num": "03", "label": "Target models", "detail": "Which LLMs or multimodal/video models you want to serve and benchmark"},
                {"num": "04", "label": "Test access", "detail": "Remote machine access, SSH sandbox, or dedicated evaluation window"},
            ],
            "nda_note": "Testing unreleased silicon or prefer private coordination? Email us directly—no public issue required.",
            "cta_email": f"Email {CONTACT_EMAIL}",
            "cta_issue": "Open Device Issue on GitHub",
            "cta_handbook": "Read HardwareGround Handbook",
        },
        "bounds": {
            "eyebrow": "03 / DISTANCE TO THE PHYSICAL LIMIT",
            "title": "How far from the bound",
            "subtitle": (
                "We care less about “how much faster than last time” and more about how far each model sits "
                "from its attainable bound and the chip’s theoretical limit—and which physical resource is in the way."
            ),
            "tab_bounds": "Distance to Bounds",
            "tab_peers": "Fellow Travellers (DP8 + EP8)",
            "tab_video": "MiniMax-H3 (Video + Audio)",
            "legend_prev": f"v{FIRST_RELEASE}",
            "legend_curr": f"v{RELEASE_VERSION} measured",
            "legend_attainable": "Attainable bound",
            "legend_theory": "Theoretical bound (100%)",
            "th_model": "Model",
            "th_prev": f"{FIRST_RELEASE} (tok/s)",
            "th_curr": f"{RELEASE_VERSION} (tok/s)",
            "th_delta": "Change",
            "th_attainable": "Attainable bound",
            "th_theory": "Theoretical bound",
            "th_peers": "Same-node open-source peers (best config)",
            "method_note": (
                "Official method: 8× NVIDIA B200 single node, DP8 + EP8, 512 requests of 8,192 input / 1,024 output tokens, "
                "256 concurrent closed-loop, TPOT ≤ 100 ms per request, accuracy verified within noise against reference engines. "
                "¹ GLM-5.3 measured on node B; Mega MoE exceeded pre-Mega-MoE attainable bound. "
                "² Hy4 neutral bound reflects GLM-5.3 efficiency; Mega MoE + fused iHC reach 5,212.5 tok/s but stay off by default pending numerics. "
                "⁴ DeepSeek-V4.1-Flash attainable bound from 2026.12.7. "
                "⁵ SGLang on DeepSeek-V4-Pro measured at 9,472 context; InferGround 2026.12.14 runs at 1M context. "
                "⁶ InferGround casts Hy4 BF16 attention input projections to FP8 at load time."
            ),
            "video_title": "MiniMax-H3 on 8× B200 (New in 2026.12.14)",
            "video_desc": (
                "Generates video with synchronized audio across text-to-video (t2va), key-frame-to-video (fl2va), "
                "and multi-reference-to-video (ref2va) via an SGLang-compatible /v1/videos API. Jobs run one at a time across all 8 GPUs."
            ),
            "video_stats": [
                {"value": "1.06×–1.24×", "label": "Estimated capacity vs. SGLang 0.5.23"},
                {"value": "1.47×–2.47×", "label": "Estimated capacity vs. vLLM-Omni 0.34.0"},
                {"value": "p90 ≤ 2×", "label": "Latency SLA relative to SGLang single-request p90"},
            ],
            "video_link": "Read MiniMax-H3 performance report",
        },
        "arch": {
            "eyebrow": "04 / ARCHITECTURE",
            "title": "One model, one device, one codebase",
            "subtitle": (
                "General frameworks accumulate shared abstractions whose regression surface grows as O(N). "
                "InferGround isolates every model × device pair so every optimization has O(1) blast radius."
            ),
            "compare_bad_tag": "SHARED FRAMEWORK · O(N)",
            "compare_bad_title": "Shared kernels & runtime dispatch",
            "compare_bad_points": [
                "One kernel or scheduler edit affects N models × M devices",
                "Lowest-common-denominator abstractions hide hardware capabilities",
                "Regression testing grows linearly with every model added",
                "Runtime flags and environment variables proliferate",
            ],
            "compare_good_tag": "INFERGROUND · O(1)",
            "compare_good_title": "Compile-time specialization",
            "compare_good_points": [
                "Model and hardware selected at build time → one specialized binary",
                "Zero cross-model or cross-device code sharing in the device layer",
                "Thin device-free Rust serving layer handles HTTP, tokenizer & KV cache",
                "New accelerator vendors plug in with only their native software stack",
            ],
            "layers_title": "Two-layer separation",
            "serving_name": "Shared Serving Layer (100% Rust, device-free)",
            "serving_items": "OpenAI / Anthropic HTTP API · Streaming & Overload (503) · Tokenizer & Chat Templates · Tool Calling & Reasoning · Structured Output · 3-Tier Cross-Request KV Cache",
            "device_name": "Isolated Device Layers (1 directory per Model × Hardware)",
            "device_items": "Custom Scheduling & Batching · Prefill / Decode & Speculative Decoding · On-Device Sampling · Weight & Memory Layout · Multi-GPU Collectives · Hardware-Specific Kernels",
            "walls_eyebrow": "WHY WE ARE STILL HALFWAY TO THE THEORETICAL BOUND",
            "walls": [
                {
                    "num": "01",
                    "title": "The 1,000 W Power Cap",
                    "body": "Under full tensor-core load on B200, SM clocks throttle from ~1,965 MHz to 1,250–1,500 MHz. Tensor cores and HBM cannot peak simultaneously; saving time in one kernel shifts power budget and clock to others.",
                },
                {
                    "num": "02",
                    "title": "Expert-Parallel Sync",
                    "body": "Every MoE layer runs two all-to-all exchanges across 8 GPUs and blocks on whichever GPU has the busiest routing load or lowest thermal clock.",
                },
                {
                    "num": "03",
                    "title": "Kernels at Real Shapes",
                    "body": "Decode steps process tens to hundreds of rows, where GEMMs, expert exchanges, and small kernels hit fixed launch latency rather than peak HBM bandwidth or FLOPs.",
                },
                {
                    "num": "04",
                    "title": "Real-World Schedules",
                    "body": "Ideal roofline models assume all requests start and finish together. In real corpora, tail requests with low draft acceptance leave only 1–2 requests running at the end.",
                },
            ],
        },
        "models": {
            "eyebrow": "05 / VALIDATED MATRIX",
            "title": "Supported models on 8× NVIDIA B200",
            "subtitle": "Every release on main passes the full GPU testkit (API, correctness, accuracy, stability, and official throughput) on 8× B200 before publication.",
            "th_model": "Model",
            "th_modality": "Modality",
            "th_layout": "Layout",
            "th_context": "Default Context",
            "th_spec": "Speculative Decode",
            "th_links": "Docs & Perf",
            "guide": "Guide",
            "perf": "Perf",
        },
        "quickstart": {
            "eyebrow": "06 / QUICK START",
            "title": "Build once. Serve with zero tuning flags.",
            "subtitle": "Compile a specialized binary for your model and hardware profile, then launch an OpenAI- and Anthropic-compatible server directly.",
            "code_comment_1": "# 1. Build for one model and one hardware profile (CUDA 13.0, Rust 1.98.1)",
            "code_comment_2": "# 2. Serve with official config compiled in (artifacts auto-cached in ~/.cache/inferground)",
            "code_comment_3": "# 3. Send an OpenAI- or Anthropic-compatible request",
            "badges": [
                "OpenAI /v1/chat/completions",
                "Anthropic /v1/messages",
                "Prometheus /metrics",
                "Structured Output & Tool Calling",
                "3-Tier KV Cache (GPU / Host / Disk)",
            ],
        },
        "blog_section": {
            "eyebrow": "02 / ENGINEERING BLOG",
            "title": "Latest & popular reads",
            "subtitle": "Architectural deep dives, physical-limit benchmarks, HardwareGround & PostGround notes, and candid perspectives from the systems front line.",
            "hero_latest": "LATEST",
            "latest_heading": "Latest Posts",
            "popular_heading": "Popular & Essential",
            "new_badge": "NEW",
            "hot_badge": "POPULAR",
            "view_all": "All posts",
            "read_more": "Read post",
        },
        "community": {
            "eyebrow": "07 / OPEN SOURCE & CONTRIBUTING",
            "title": "Use InferGround as your baseline—and build with us.",
            "subtitle": (
                "InferGround is Apache 2.0 licensed. Every release on main is validated on real hardware via testkit. "
                "Fork a model × device directory to push kernels further, or reach out to collaborate on new hardware."
            ),
            "cta_devices": "Submit Test Hardware",
            "cta_contrib": "Contributing Guide",
            "cta_email": "Email Us",
        },
        "blog_page": {
            "title": "Blog — InferGround",
            "heading": "Engineering Blog",
            "subtitle": "Release notes, physical-limit measurements, kernel engineering, and architectural trade-offs from InferGround.",
            "all_tags": "All",
            "search_placeholder": "Filter posts by keyword...",
            "empty": "No posts match the current filter.",
            "min_read": "min read",
            "back_to_blog": "← Back to all posts",
            "on_this_page": "On this page",
            "read_in_alt": "阅读中文版",
            "rss_label": "RSS Feed",
            "published": "Published",
            "author": "Author",
        },
        "handbook": {
            "eyebrow": "HARDWAREGROUND PARTNER HANDBOOK",
            "sidebar_title": "Chapters",
            "resources_title": "Resources",
            "intro_link": "HardwareGround Overview",
            "repo_link": "GitHub Source",
            "quickstart_link": "30-Min Vendor Quickstart",
            "edit_source": "View source on GitHub",
            "prev_chapter": "Previous chapter",
            "next_chapter": "Next chapter",
            "read_in_alt": "阅读中文手册",
            "min_read": "min read",
            "on_this_page": "On this page",
            "desc": "Complete partner technical handbook for HardwareGround: foundations, 4 flagship model dataflows, all 24 C99 ABI operators, and 3-gate verification.",
        },
        "footer": {
            "tagline": "Exploring the physical limits of inference.",
            "license": "Apache License 2.0 · Open Source",
            "contact_label": "Contact",
            "links_project": "Project",
            "links_resources": "Resources",
            "handbook": "HardwareGround Handbook",
            "docs": "Documentation",
            "changelog": "Changelog",
            "contributing": "Contributing",
            "issues": "Call for Devices",
            "rss": "RSS Feed",
        },
        "not_found": {
            "title": "404 — Page not found · InferGround",
            "heading": "Signal lost beyond the bound.",
            "body": "The page you requested does not exist on inferground.org.",
            "home_cta": "Return to Homepage",
            "blog_cta": "Browse Blog",
        },
    },
    "zh": {
        "lang_code": "zh-CN",
        "lang_name": "简体中文",
        "alt_lang_label": "English",
        "site_title": "InferGround — 探索推理的物理极限",
        "site_desc": "用 Rust 和 CUDA 编写的开源推理引擎，面向单机 NVIDIA Blackwell 服务器。一个模型、一种设备、一套代码。",
        "nav": {
            "home": "概览",
            "devices": "征集硬件",
            "hg": "HardwareGround",
            "hg_overview": "项目介绍",
            "hg_overview_desc": "开源 C99 硬件算子契约与实测认证基座",
            "hg_handbook": "合作伙伴使用手册",
            "hg_handbook_desc": "5 章完整技术手册：Roofline、四模型、24 组算子与三道门",
            "hg_repo": "GitHub 仓库",
            "benchmarks": "性能边界",
            "architecture": "架构设计",
            "models": "模型矩阵",
            "blog": "博客",
            "github": "GitHub",
        },
        "hero": {
            "badge": f"版本 {RELEASE_VERSION} · 8× NVIDIA B200 · 长期征集测试硬件 · APACHE 2.0",
            "title_line1": "探索推理的",
            "title_line2": "物理极限。",
            "subtitle": (
                "InferGround 是一个用 Rust 和 CUDA 编写的开源推理引擎，面向数据中心单机服务器。"
                "每一版模型在每一种设备上都是独立代码库，编译为单个零调优参数的二进制文件——我们正在长期征集各类加速硬件，共同探索其推理物理极限。"
            ),
            "cta_devices": "提供测试硬件",
            "cta_blog": "阅读工程博客",
            "cta_quickstart": "快速开始",
            "cta_github": "GitHub",
            "metrics": [
                {"value": "O(1)", "label": "每次优化的回归影响范围"},
                {"value": "24,255", "unit": "tok/s", "label": "DeepSeek-V4.1-Flash · 8× B200"},
                {"value": "单二进制", "label": "Rust + 原生栈，无 Python 运行时"},
                {"value": "硬件征集中", "label": "欢迎提供 GPU / NPU / ASIC 测机"},
            ],
        },
        "call_devices": {
            "eyebrow": "01 / 征集测试硬件 · CALL FOR DEVICES",
            "badge": "长期征集数据中心加速卡与测试机",
            "title": "拥有尚未支持的加速硬件？欢迎提供测试环境，我们一起把它推向物理极限。",
            "subtitle": (
                "首版运行在 8× NVIDIA B200，但 InferGround 的零设备代码 Rust 服务层从第一天起就为所有数据中心芯片设计。"
                "如果你是芯片厂商、云厂商或算力集群团队，拥有尚未适配的 GPU、NPU 或专用加速卡，欢迎与我们合作适配与压测。"
            ),
            "pillars": [
                {
                    "title": "只依赖厂商原生软件栈",
                    "body": "无需先移植第三方框架或 Python 运行时，只需提供运行时、构建期内核编译器与集合通信库即可接入。",
                },
                {
                    "title": "整套服务层与测试套件现成可用",
                    "body": "直接复用 OpenAI / Anthropic 协议、结构化输出、三级 KV 缓存与完整 testkit 黑盒验证体系。",
                },
                {
                    "title": "用同一把物理标尺公开实测",
                    "body": "与你的团队联合把硬件性能推到极限，并按统一方法报告实测吞吐与可达/理论上界的距离。",
                },
            ],
            "checklist_title": "联系我们时，请附上以下信息",
            "checklist": [
                {"num": "01", "label": "硬件规格", "detail": "设备型号、单机卡数及卡间互联拓扑（如 NVLink / HCCS / RoCE / PCIe）"},
                {"num": "02", "label": "软件栈版本", "detail": "驱动、设备运行时、内核编译器及集合通信库的版本信息"},
                {"num": "03", "label": "目标模型", "detail": "希望在该设备上重点适配、调优与基准测试的模型清单"},
                {"num": "04", "label": "测试方式", "detail": "可提供的远程测机权限、SSH 环境或阶段性评估窗口"},
            ],
            "nda_note": "涉及未发布芯片或需要私下沟通？可直接发送邮件联系，无需在公开 Issue 中披露细节。",
            "cta_email": f"发送邮件至 {CONTACT_EMAIL}",
            "cta_issue": "在 GitHub 提交硬件征集 Issue",
            "cta_handbook": "阅读 HardwareGround 使用手册",
        },
        "bounds": {
            "eyebrow": "03 / 离物理极限还有多远",
            "title": "实测吞吐与两道上界",
            "subtitle": (
                "我们关心的不只是“比上一版快多少”，而是“离可达上界和芯片理论上界还有多远，究竟卡在哪一项物理资源上”。"
            ),
            "tab_bounds": "离上界的距离",
            "tab_peers": "同机开源引擎对照 (DP8 + EP8)",
            "tab_video": "MiniMax-H3（有声视频）",
            "legend_prev": f"v{FIRST_RELEASE}",
            "legend_curr": f"v{RELEASE_VERSION} 实测",
            "legend_attainable": "可达上界",
            "legend_theory": "理论上界 (100%)",
            "th_model": "模型",
            "th_prev": f"{FIRST_RELEASE} (tok/s)",
            "th_curr": f"{RELEASE_VERSION} (tok/s)",
            "th_delta": "变化",
            "th_attainable": "可达上界",
            "th_theory": "理论上界",
            "th_peers": "同机开源引擎最佳配置对照",
            "method_note": (
                "官方测法：单机 8× NVIDIA B200，DP8 + EP8，512 条请求（输入 8,192 / 输出 1,024 token），256 路闭环并发，"
                "每条请求平均 TPOT ≤ 100 ms，精度与参考引擎差异在统计噪声以内。"
                "¹ GLM-5.3 在 B 机测量；Mega MoE 默认开启后已超过原不含 Mega MoE 的可达上界。"
                "² Hy4 中性上界对应 GLM-5.3 效率；打开 Mega MoE 与融合 iHC 可达 5,212.5 tok/s，因数值/精度检验尚未通过暂默认关闭。"
                "⁴ DeepSeek-V4.1-Flash 可达上界沿用 2026.12.7。"
                "⁵ DeepSeek-V4-Pro 的 SGLang 对照在 9,472 上下文下测得；InferGround 2026.12.14 在默认 1M 上下文下运行。"
                "⁶ Hy4 加载时将 BF16 注意力输入投影转为 FP8。"
            ),
            "video_title": "8× B200 上的 MiniMax-H3（2026.12.14 新增）",
            "video_desc": (
                "首个有声视频模型，单服务支持文生视频（t2va）、关键帧生视频（fl2va）与多参考生视频（ref2va），"
                "兼容 SGLang /v1/videos 接口，在单机 8 张卡上一次运行一个任务。"
            ),
            "video_stats": [
                {"value": "1.06×–1.24×", "label": "估算容量对比 SGLang 0.5.23"},
                {"value": "1.47×–2.47×", "label": "估算容量对比 vLLM-Omni 0.34.0"},
                {"value": "p90 ≤ 2×", "label": "延迟限制（相对 SGLang 单请求 p90）"},
            ],
            "video_link": "查看 MiniMax-H3 完整性能报告",
        },
        "arch": {
            "eyebrow": "04 / 架构设计",
            "title": "一个模型、一种设备、一套代码",
            "subtitle": (
                "通用框架的共享抽象层会让每次优化的回归代价呈 O(N) 增长。"
                "InferGround 将每个“模型 × 设备”彻底隔离，使每一次优化的复杂度始终保持 O(1)。"
            ),
            "compare_bad_tag": "共享模块框架 · O(N)",
            "compare_bad_title": "跨模型跨硬件共用抽象层",
            "compare_bad_points": [
                "改动一个内核或调度器会影响 N 个模型 × M 种设备",
                "面向多硬件的“最大公约数”抽象压制了新芯片的专用能力",
                "回归测试范围随项目扩大线性膨胀，优化被迫放慢",
                "运行时开关和环境变量越积越多，难以维护",
            ],
            "compare_good_tag": "INFERGROUND · O(1)",
            "compare_good_title": "编译时特化与完全隔离",
            "compare_good_points": [
                "构建时选定模型与设备，产出唯一专用的单个二进制",
                "设备层代码在组合之间完全不共用，优化无历史包袱",
                "极薄的纯 Rust 服务层处理 HTTP、分词与跨请求缓存，不含设备代码",
                "新硬件厂商只需用自己的原生软件栈实现设备层即可接入",
            ],
            "layers_title": "清晰的两层结构",
            "serving_name": "共用服务层（纯 Rust，零设备代码）",
            "serving_items": "OpenAI / Anthropic HTTP API · 流式与过载控制（503）· 分词与对话模板 · 工具调用与推理内容 · 结构化输出 · 三级跨请求 KV 缓存",
            "device_name": "独立设备层（每个「模型 × 硬件」独立目录）",
            "device_items": "专属批处理与调度 · Prefill / Decode 与投机解码 · 设备上采样 · 权重与显存布局 · 多卡集合通信 · 硬件专用内核",
            "walls_eyebrow": "为什么今天距离理论上界仍在半路上",
            "walls": [
                {
                    "num": "01",
                    "title": "1,000 W 功耗上限",
                    "body": "张量核满载时 B200 的 SM 时钟从约 1,965 MHz 降至 1,250–1,500 MHz，张量核与 HBM 无法同时跑满；一个内核省下的时间常转化为其他内核的降频。",
                },
                {
                    "num": "02",
                    "title": "专家并行的跨卡同步",
                    "body": "每个 MoE 层都要在 8 张卡间完成两次 All-to-All 交换，并等待路由最忙或时钟最低的那张卡。",
                },
                {
                    "num": "03",
                    "title": "真实形状下的内核开销",
                    "body": "解码步往往只有几十到几百行，GEMM、专家交换与小内核受限于每次启动的固定延迟，而非理论带宽或算力峰值。",
                },
                {
                    "num": "04",
                    "title": "真实语料的尾部调度",
                    "body": "理想模型假设所有请求同起同落；真实负载中总有个别请求草稿命中率偏低，收尾阶段只剩一两个请求拖长整体窗口。",
                },
            ],
        },
        "models": {
            "eyebrow": "05 / 验证范围",
            "title": "8× NVIDIA B200 支持的模型矩阵",
            "subtitle": "main 分支上的每一个发布版本都在 8× B200 上通过了完整的 testkit 验证（API、正确性、精度、稳定性与官方吞吐）。",
            "th_model": "模型",
            "th_modality": "模态",
            "th_layout": "并行布局",
            "th_context": "默认上下文",
            "th_spec": "投机解码",
            "th_links": "文档与性能",
            "guide": "指南",
            "perf": "性能",
        },
        "quickstart": {
            "eyebrow": "06 / 快速开始",
            "title": "一次构建，零调优参数直接上线。",
            "subtitle": "针对目标模型与硬件配置编译出专用二进制，官方服务配置已内置其中，直接启动兼容 OpenAI 与 Anthropic 协议的服务。",
            "code_comment_1": "# 1. 为指定模型与硬件配置构建（CUDA 13.0，Rust 1.98.1）",
            "code_comment_2": "# 2. 启动服务（首次自动准备运行时产物并缓存在 ~/.cache/inferground）",
            "code_comment_3": "# 3. 发送兼容 OpenAI 或 Anthropic 协议的请求",
            "badges": [
                "OpenAI /v1/chat/completions",
                "Anthropic /v1/messages",
                "Prometheus /metrics",
                "结构化输出与工具调用",
                "三级 KV 缓存（显存 / 主机内存 / 磁盘）",
            ],
        },
        "blog_section": {
            "eyebrow": "02 / 工程博客 · LATEST & POPULAR",
            "title": "最新更新与热门精选",
            "subtitle": "系统架构复盘、物理极限实测、HardwareGround 与 PostGround 深度解析，以及来自 AI 算力基础设施一线的思考。",
            "hero_latest": "最新文章",
            "latest_heading": "最新发布",
            "popular_heading": "热门精选",
            "new_badge": "最新",
            "hot_badge": "热门",
            "view_all": "查看全部文章",
            "read_more": "阅读全文",
        },
        "community": {
            "eyebrow": "07 / 开源共建",
            "title": "以 InferGround 为基线，与我们一起探索极限。",
            "subtitle": (
                "InferGround 以 Apache 2.0 协议开源，main 上每个发布版均通过真实硬件 testkit 全量验证。"
                "欢迎基于独立模型 × 设备目录继续优化，或直接联系我们开展新硬件适配合作。"
            ),
            "cta_devices": "提供测试硬件",
            "cta_contrib": "贡献指南",
            "cta_email": "邮件联系",
        },
        "blog_page": {
            "title": "工程博客 — InferGround",
            "heading": "工程博客",
            "subtitle": "InferGround 的版本发布说明、物理极限测量方法、内核工程实践与架构权衡。",
            "all_tags": "全部",
            "search_placeholder": "按关键词筛选文章...",
            "empty": "没有符合当前条件的文章。",
            "min_read": "分钟阅读",
            "back_to_blog": "← 返回全部文章",
            "on_this_page": "本页目录",
            "read_in_alt": "Read in English",
            "rss_label": "RSS 订阅",
            "published": "发布日期",
            "author": "作者",
        },
        "handbook": {
            "eyebrow": "HARDWAREGROUND 合作伙伴使用手册",
            "sidebar_title": "手册目录",
            "resources_title": "相关资源",
            "intro_link": "HardwareGround 项目介绍",
            "repo_link": "GitHub 仓库源码",
            "quickstart_link": "30 分钟快速接入指南",
            "edit_source": "在 GitHub 查看本页源码",
            "prev_chapter": "上一章",
            "next_chapter": "下一章",
            "read_in_alt": "Read in English",
            "min_read": "分钟阅读",
            "on_this_page": "本页目录",
            "desc": "HardwareGround 合作伙伴完整技术手册：底层基础与 Roofline、四大目标模型架构、24 组 C99 ABI 原语算子精讲与三道门验收排错。",
        },
        "footer": {
            "tagline": "探索推理的物理极限。",
            "license": "Apache License 2.0 · 开源项目",
            "contact_label": "联系邮箱",
            "links_project": "项目",
            "links_resources": "资源",
            "handbook": "HardwareGround 使用手册",
            "docs": "技术文档",
            "changelog": "更新日志",
            "contributing": "参与贡献",
            "issues": "硬件适配征集",
            "rss": "RSS 订阅",
        },
        "not_found": {
            "title": "404 — 页面未找到 · InferGround",
            "heading": "页面已超出边界。",
            "body": "你访问的路径在 inferground.org 上不存在。",
            "home_cta": "返回首页",
            "blog_cta": "浏览博客",
        },
    },
}
