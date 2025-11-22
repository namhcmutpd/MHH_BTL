# Reachability_sym.py — Frontier-based symbolic reachability
from dataclasses import dataclass
from typing import Dict, List, Optional, Set
from time import perf_counter
from dd import autoref as _bdd

from src.models.petri_net import PetriNet
from src.parser.pnml_parser import parse_pnml
from src.analysis.BDD_symbolic import BDDEncoding, build_encoding_from_net

@dataclass
class SymbolicResult:
    S: _bdd.Function
    count: int
    nodes: int
    iterations: int
    time_sec: float
    enc: Optional[BDDEncoding]

# -------- helpers --------
def _rename_xp_to_x(bdd: _bdd.BDD, rename: Dict[str, _bdd.Function], u: _bdd.Function) -> _bdd.Function:
    return bdd.let(rename, u)

def _count_states(bdd: _bdd.BDD, u: _bdd.Function, x_vars: List[str]) -> int:
    try:
        sup = bdd.support(u)
        extra = sup - set(x_vars)
        if extra:
            # để “SKIPPED” ở test khi count không thuần x
            return -1
        # một số phiên bản dd không nhận nvars => bắt try
        try:
            return int(bdd.count(u, nvars=len(x_vars)))
        except TypeError:
            return int(bdd.count(u))
    except Exception:
        return -1

def _node_count_safe(bdd: _bdd.BDD, u: _bdd.Function) -> int:
    # tương thích nhiều version dd
    if hasattr(bdd, "dag_size"):
        try: return int(bdd.dag_size(u))
        except Exception: pass
    if hasattr(bdd, "size"):
        try: return int(bdd.size(u))
        except Exception: pass
    try: return int(len(bdd))
    except Exception: return 0

def _build_rename_map(bdd: _bdd.BDD, x_vars: List[str], xprime_vars: List[str]) -> Dict[str, _bdd.Function]:
    return {xp: bdd.var(x) for x, xp in zip(x_vars, xprime_vars)}

# -------- core: frontier-based --------
def symbolic_frontier_partitioned(enc: BDDEncoding,
                                  max_iters: Optional[int] = None,
                                  gc_interval: int = 10,
                                  verbose: bool = False,
                                  do_count: bool = True) -> SymbolicResult:
    bdd = enc.bdd
    S = Frontier = enc.init
    iters = 0
    start = perf_counter()

    rename = _build_rename_map(bdd, enc.x_vars, enc.xprime_vars)

    if Frontier == bdd.false:
        dt = perf_counter() - start
        return SymbolicResult(S, _count_states(bdd, S, enc.x_vars) if do_count else -1,
                              _node_count_safe(bdd, S), 0, dt, enc)

    while Frontier != bdd.false and (max_iters is None or iters < max_iters):
        iters += 1
        Post_sum = bdd.false
        for t, Rt in enc.relations_per_t.items():
            need = enc.support_per_t[t]
            SR = Frontier & Rt
            if SR == bdd.false:
                continue
            Img = bdd.exist(need, SR)
            Img = _rename_xp_to_x(bdd, rename, Img)
            Post_sum |= Img

        New = Post_sum & (~S)
        if New == bdd.false:
            break
        S |= New
        Frontier = New

        if gc_interval and iters % gc_interval == 0:
            bdd.collect_garbage()
        if verbose and iters % 10 == 0:
            try: print(f"[iter {iters}] nodes≈{_node_count_safe(bdd, S)}")
            except Exception: pass

    bdd.collect_garbage()
    dt = perf_counter() - start
    return SymbolicResult(S,
                          _count_states(bdd, S, enc.x_vars) if do_count else -1,
                          _node_count_safe(bdd, S),
                          iters, dt, enc)

def symbolic_frontier_monolithic(enc: BDDEncoding,
                                 max_iters: Optional[int] = None,
                                 gc_interval: int = 10,
                                 verbose: bool = False,
                                 do_count: bool = True) -> SymbolicResult:
    bdd = enc.bdd
    S = Frontier = enc.init
    iters = 0
    start = perf_counter()

    rename = _build_rename_map(bdd, enc.x_vars, enc.xprime_vars)
    x_set = set(enc.x_vars)

    if Frontier == bdd.false:
        dt = perf_counter() - start
        return SymbolicResult(S, _count_states(bdd, S, enc.x_vars) if do_count else -1,
                              _node_count_safe(bdd, S), 0, dt, enc)

    while Frontier != bdd.false and (max_iters is None or iters < max_iters):
        iters += 1
        SR = Frontier & enc.relation_all
        if SR == bdd.false:
            break
        Post = bdd.exist(x_set, SR)
        Post = _rename_xp_to_x(bdd, rename, Post)
        New = Post & (~S)
        if New == bdd.false:
            break
        S |= New
        Frontier = New

        if gc_interval and iters % gc_interval == 0:
            bdd.collect_garbage()
        if verbose and iters % 10 == 0:
            try: print(f"[iter {iters}] nodes≈{_node_count_safe(bdd, S)}")
            except Exception: pass

    bdd.collect_garbage()
    dt = perf_counter() - start
    return SymbolicResult(S,
                          _count_states(bdd, S, enc.x_vars) if do_count else -1,
                          _node_count_safe(bdd, S),
                          iters, dt, enc)

# -------- entry points (API) --------
def run_symbolic_from_net(net: PetriNet,
                          partitioned: bool = True,
                          cleanup: bool = True,
                          gc_interval: int = 10,
                          verbose: bool = False,
                          do_count: bool = True,
                          **kwargs) -> SymbolicResult:
    enc = build_encoding_from_net(net)
    try:
        if partitioned:
            res = symbolic_frontier_partitioned(enc, gc_interval=gc_interval,
                                                verbose=verbose, do_count=do_count, **kwargs)
        else:
            res = symbolic_frontier_monolithic(enc, gc_interval=gc_interval,
                                               verbose=verbose, do_count=do_count, **kwargs)

        if cleanup:
            try:
                res.S = enc.bdd.false
                enc.init = enc.bdd.false
                for k in enc.relations_per_t:
                    enc.relations_per_t[k] = enc.bdd.false
                enc.relation_all = enc.bdd.false
                enc.bdd.collect_garbage()
                res.enc = None
            except Exception:
                pass
        return res
    except Exception:
        try: enc.bdd.collect_garbage()
        finally: pass
        raise

def run_symbolic_from_pnml(pnml_path: str, partitioned: bool = True, **kwargs) -> SymbolicResult:
    net = parse_pnml(pnml_path)
    return run_symbolic_from_net(net, partitioned=partitioned, **kwargs)