# BDD_symbolic.py  — Frontier-based support
from dataclasses import dataclass
from typing import List, Dict, Tuple, Set
from dd import autoref as _bdd
import re

from src.models.petri_net import PetriNet

def _sanitize(name: str) -> str:
    return re.sub(r'\W|^(?=\d)', '_', name)

def _prime_name(p: str) -> str:
    return f"{p}_p"

@dataclass
class BDDEncoding:
    bdd: _bdd.BDD
    place_order: List[str]                  # id gốc
    x_vars: List[str]                       # tên biến đã sanitize (x)
    xprime_vars: List[str]                  # tên biến đã sanitize (x')
    init: _bdd.Function                     # I(x)
    # cho frontier-partitioned/monolithic:
    relation_all: _bdd.Function             # OR_t R_t
    relations_per_t: Dict[str, _bdd.Function]   # R_t
    support_per_t: Dict[str, Set[str]]          # tập biến x cần lượng từ cho mỗi t

def build_bdd_manager(place_order: List[str]) -> tuple[_bdd.BDD, List[str], List[str]]:
    bdd = _bdd.BDD()
    x_vars, xprime_vars = [], []
    # INTERLEAVED: khai báo theo cặp x, x'
    for p in place_order:
        x = _sanitize(p)
        xp = _prime_name(x)
        bdd.declare(x, xp)
        x_vars.append(x)
        xprime_vars.append(xp)
    return bdd, x_vars, xprime_vars

def encode_initial_marking(bdd: _bdd.BDD,
                           place_order: List[str],
                           init_vector: Tuple[int, ...]) -> _bdd.Function:
    if len(init_vector) != len(place_order):
        raise ValueError("init_vector and place_order must have the same length")
    node = bdd.true
    for p, val in zip(place_order, init_vector):
        v = bdd.var(_sanitize(p))
        node = node & v if val else node & ~v
    return node

def _eq(bdd: _bdd.BDD, u: _bdd.Function, v: _bdd.Function) -> _bdd.Function:
    # XNOR = not XOR
    return bdd.apply('not', bdd.apply('xor', u, v))

def _encode_single_transition(
    bdd: _bdd.BDD,
    all_places_sanitized: List[str],
    pre_s: Set[str],
    post_s: Set[str]
) -> _bdd.Function:
    # Enabled_t(x): mọi input có token, và các post-only phải đang 0 để không vi phạm 1-safe
    enabled = bdd.true
    for p in pre_s:
        enabled = enabled & bdd.var(p)
    for p in (post_s - pre_s):
        enabled = enabled & ~bdd.var(p)

    # Effect_t(x,x')
    effect = bdd.true
    for p in all_places_sanitized:
        x = bdd.var(p)
        xp = bdd.var(_prime_name(p))
        if p in pre_s and p not in post_s:      # consume -> x' = 0
            effect = effect & ~xp
        elif p in post_s and p not in pre_s:    # produce -> x' = 1
            effect = effect & xp
        elif p in pre_s and p in post_s:        # self-loop -> x' = 1 (theo bản bạn đang dùng)
            effect = effect & xp
        else:                                   # external -> x' == x
            effect = effect & _eq(bdd, x, xp)

    return enabled & effect

def build_encoding_from_net(net: PetriNet) -> BDDEncoding:
    place_order = net.get_place_order()
    init_vec = net.get_initial_marking_vector(place_order)

    bdd, x_vars, xprime_vars = build_bdd_manager(place_order)
    init = encode_initial_marking(bdd, place_order, init_vec)

    all_places_s = [_sanitize(p) for p in place_order]
    relations_per_t: Dict[str, _bdd.Function] = {}
    support_per_t: Dict[str, Set[str]] = {}

    relation_all = bdd.false
    for t in sorted(list(net.transitions)):
        pre_s  = set(_sanitize(p) for p in net.input_arcs.get(t, []))
        post_s = set(_sanitize(p) for p in net.output_arcs.get(t, []))

        Rt = _encode_single_transition(bdd, all_places_s, pre_s, post_s)
        relations_per_t[t] = Rt
        relation_all = relation_all | Rt

        # support của R_t: chỉ giữ biến x để ∃
        sup = bdd.support(Rt)
        x_need = {v for v in sup if v in set(x_vars)}
        support_per_t[t] = x_need

    return BDDEncoding(
        bdd=bdd,
        place_order=place_order,
        x_vars=x_vars,
        xprime_vars=xprime_vars,
        init=init,
        relation_all=relation_all,
        relations_per_t=relations_per_t,
        support_per_t=support_per_t,
    )