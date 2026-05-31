"""
gpu_viz/metrics.py — Metric categorization, derived calculations, and analysis.

Maps raw ncu metric names to semantic categories and computes:
  - Occupancy (achieved, theoretical, limiters)
  - Bottleneck classification (compute vs memory vs latency)
  - Stall reason rankings
  - Memory subsystem breakdown
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from gpu_viz.parser import KernelReport


# ---------------------------------------------------------------------------
# Metric name → semantic alias mappings
# (all ncu metric names in snake_case as used in CSV exports)
# ---------------------------------------------------------------------------

OCCUPANCY_METRICS: Dict[str, str] = {
    "sm__warps_active.avg.pct_of_peak_sustained_active": "achieved_occupancy",
    "sm__warps_active.avg.per_cycle_active": "achieved_warps",
    "launch__occupancy_theoretical_warps_per_scheduler": "theoretical_warps",
    "launch__registers_per_thread": "registers_per_thread",
    "launch__shared_mem_per_block_static": "shared_mem_bytes",
    "launch__shared_mem_per_block_dynamic": "shared_mem_dyn_bytes",
    "launch__block_size": "block_size",
    "sm__maximum_warps_per_active_cycle_pct": "max_warps_pct",
    "smsp__active_warps_avg.avg.pct_of_peak_sustained_active": "avg_active_warps_pct",
}

THROUGHPUT_METRICS: Dict[str, str] = {
    "sm__throughput.avg.pct_of_peak_sustained_elapsed": "sm_throughput_pct",
    "gpu__compute_memory_throughput.avg.pct_of_peak_sustained_elapsed": "memory_throughput_pct",
    "l1tex__throughput.avg.pct_of_peak_sustained_elapsed": "l1_throughput_pct",
    "lts__throughput.avg.pct_of_peak_sustained_elapsed": "l2_throughput_pct",
    "dram__throughput.avg.pct_of_peak_sustained_elapsed": "dram_throughput_pct",
    "smsp__sass_thread_inst_executed_op_fadd_pred_on.avg.pct_of_peak_sustained_active": "fp32_throughput_pct",
    "smsp__sass_thread_inst_executed_op_dfma_pred_on.avg.pct_of_peak_sustained_active": "fp64_throughput_pct",
    "smsp__sass_thread_inst_executed_op_hmma_pred_on.avg.pct_of_peak_sustained_active": "tensor_throughput_pct",
}

STALL_METRICS: Dict[str, str] = {
    "smsp__warp_issue_stall_long_scoreboard_per_warp_active.avg.pct_of_peak_sustained_active": "stall_memory",
    "smsp__warp_issue_stall_math_throttle_per_warp_active.avg.pct_of_peak_sustained_active": "stall_math",
    "smsp__warp_issue_stall_not_selected_per_warp_active.avg.pct_of_peak_sustained_active": "stall_not_selected",
    "smsp__warp_issue_stall_barrier_per_warp_active.avg.pct_of_peak_sustained_active": "stall_barrier",
    "smsp__warp_issue_stall_membar_per_warp_active.avg.pct_of_peak_sustained_active": "stall_membar",
    "smsp__warp_issue_stall_short_scoreboard_per_warp_active.avg.pct_of_peak_sustained_active": "stall_short_sb",
    "smsp__warp_issue_stall_no_instruction_per_warp_active.avg.pct_of_peak_sustained_active": "stall_no_instr",
}

MEMORY_METRICS: Dict[str, str] = {
    "l1tex__t_sector_hit_rate.pct": "l1_hit_rate",
    "lts__t_sector_hit_rate.pct": "l2_hit_rate",
    "l1tex__average_t_sectors_per_request_pipe_lsu_mem_global_op_ld.ratio": "l1_sectors_per_req",
    "smsp__sass_average_data_bytes_per_sector_mem_global_op_ld.pct": "global_load_efficiency",
    "smsp__sass_average_data_bytes_per_sector_mem_global_op_st.pct": "global_store_efficiency",
}

DURATION_METRICS = {
    "gpu__time_duration.sum",
    "gpc__cycles_elapsed.max",
    "sm__cycles_elapsed.max",
}

# ---------------------------------------------------------------------------
# Derived analysis
# ---------------------------------------------------------------------------

@dataclass
class OccupancyAnalysis:
    achieved_pct: float = 0.0          # 0–100%
    theoretical_pct: float = 0.0       # 0–100%
    registers_per_thread: int = 0
    shared_mem_bytes: int = 0
    block_size: int = 0
    limiter: str = "unknown"           # "registers" | "shared_mem" | "block_size" | "warps" | "unknown"


@dataclass
class BottleneckAnalysis:
    classification: str = "unknown"    # "compute" | "memory" | "latency" | "unknown"
    sm_throughput_pct: float = 0.0
    memory_throughput_pct: float = 0.0
    l1_throughput_pct: float = 0.0
    l2_throughput_pct: float = 0.0
    dram_throughput_pct: float = 0.0
    fp32_throughput_pct: float = 0.0


@dataclass
class StallReason:
    name: str
    alias: str
    pct: float


@dataclass
class MemoryAnalysis:
    l1_hit_rate: float = 0.0
    l2_hit_rate: float = 0.0
    l1_throughput_pct: float = 0.0
    l2_throughput_pct: float = 0.0
    dram_throughput_pct: float = 0.0
    global_load_efficiency: float = 0.0
    global_store_efficiency: float = 0.0


@dataclass
class KernelAnalysis:
    occupancy: OccupancyAnalysis = field(default_factory=OccupancyAnalysis)
    bottleneck: BottleneckAnalysis = field(default_factory=BottleneckAnalysis)
    stalls: List[StallReason] = field(default_factory=list)
    memory: MemoryAnalysis = field(default_factory=MemoryAnalysis)


def _alias_metrics(kernel: KernelReport, alias_map: Dict[str, str]) -> Dict[str, float]:
    """Extract metrics matching any key in alias_map, returning alias→value dict."""
    result: Dict[str, float] = {}
    raw = kernel.metrics
    for raw_name, alias in alias_map.items():
        # Exact match
        if raw_name in raw:
            result[alias] = raw[raw_name]
            continue
        # Partial match (ncu may add suffixes)
        for k, v in raw.items():
            if raw_name in k or k in raw_name:
                result[alias] = v
                break
    return result


def analyze_occupancy(kernel: KernelReport) -> OccupancyAnalysis:
    m = _alias_metrics(kernel, OCCUPANCY_METRICS)
    oa = OccupancyAnalysis()
    oa.achieved_pct = m.get("achieved_occupancy", 0.0)
    oa.theoretical_pct = m.get("max_warps_pct", 0.0)
    oa.registers_per_thread = int(m.get("registers_per_thread", 0))
    oa.shared_mem_bytes = int(m.get("shared_mem_bytes", 0) + m.get("shared_mem_dyn_bytes", 0))
    oa.block_size = int(m.get("block_size", 0))

    # Determine primary limiter
    if oa.registers_per_thread >= 64:
        oa.limiter = "registers"
    elif oa.shared_mem_bytes >= 32768:
        oa.limiter = "shared_mem"
    elif oa.block_size <= 64 or oa.block_size >= 1024:
        oa.limiter = "block_size"
    elif oa.achieved_pct > 0:
        oa.limiter = "warps"
    else:
        oa.limiter = "unknown"

    return oa


def analyze_bottleneck(kernel: KernelReport) -> BottleneckAnalysis:
    m = _alias_metrics(kernel, THROUGHPUT_METRICS)
    ba = BottleneckAnalysis()
    ba.sm_throughput_pct = m.get("sm_throughput_pct", 0.0)
    ba.memory_throughput_pct = m.get("memory_throughput_pct", 0.0)
    ba.l1_throughput_pct = m.get("l1_throughput_pct", 0.0)
    ba.l2_throughput_pct = m.get("l2_throughput_pct", 0.0)
    ba.dram_throughput_pct = m.get("dram_throughput_pct", 0.0)
    ba.fp32_throughput_pct = m.get("fp32_throughput_pct", 0.0)

    if ba.sm_throughput_pct == 0 and ba.memory_throughput_pct == 0:
        ba.classification = "unknown"
    elif ba.sm_throughput_pct >= ba.memory_throughput_pct:
        ba.classification = "compute"
    else:
        ba.classification = "memory"

    return ba


def analyze_stalls(kernel: KernelReport) -> List[StallReason]:
    m = _alias_metrics(kernel, STALL_METRICS)
    stalls = []
    for alias, pct in sorted(m.items(), key=lambda x: -x[1]):
        if pct > 0:
            stalls.append(StallReason(
                name=alias.replace("stall_", "").replace("_", " ").title(),
                alias=alias,
                pct=pct,
            ))
    return stalls


def analyze_memory(kernel: KernelReport) -> MemoryAnalysis:
    m = _alias_metrics(kernel, {**MEMORY_METRICS, **THROUGHPUT_METRICS})
    ma = MemoryAnalysis()
    ma.l1_hit_rate = m.get("l1_hit_rate", 0.0)
    ma.l2_hit_rate = m.get("l2_hit_rate", 0.0)
    ma.l1_throughput_pct = m.get("l1_throughput_pct", 0.0)
    ma.l2_throughput_pct = m.get("l2_throughput_pct", 0.0)
    ma.dram_throughput_pct = m.get("dram_throughput_pct", 0.0)
    ma.global_load_efficiency = m.get("global_load_efficiency", 0.0)
    ma.global_store_efficiency = m.get("global_store_efficiency", 0.0)
    return ma


def analyze_kernel(kernel: KernelReport) -> KernelAnalysis:
    """Run all analyses on a single kernel."""
    return KernelAnalysis(
        occupancy=analyze_occupancy(kernel),
        bottleneck=analyze_bottleneck(kernel),
        stalls=analyze_stalls(kernel),
        memory=analyze_memory(kernel),
    )
