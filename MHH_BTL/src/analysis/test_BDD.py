import sys
import os

# --- Thiết lập đường dẫn (Giống như main.py của bạn) ---
script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, '..', '..')) # Đi lùi 2 cấp
sys.path.insert(0, project_root)
# ----------------------------------------------------

from src.models.petri_net import PetriNet
from typing import List, Dict, Tuple
from .BDD_symbolic import build_encoding_from_net, BDDEncoding, _sanitize, _prime_name
from dd import autoref as _bdd

def setup_mutex_net() -> PetriNet:
    """
    Tạo thủ công mạng Petri 'mutex' (test6.pnml) để test.
    Trạng thái ban đầu M0: (P1_wait=1, P2_wait=1, Resource_free=1)
    Trạng thái M1 (T1 fires): (P1_use=1, P2_wait=1, Resource_free=0)
    Trạng thái M2 (T2 fires): (P1_wait=1, P2_use=1, Resource_free=0)
    """
    net = PetriNet()
    
    # 5 Places (Thứ tự alphabet: P1_use, P1_wait, P2_use, P2_wait, Resource_free)
    net.places = {
        'P1_wait': 1,
        'P1_use': 0,
        'P2_wait': 1,
        'P2_use': 0,
        'Resource_free': 1
    }
    
    # 4 Transitions
    net.transitions = {'T1_get', 'T1_release', 'T2_get', 'T2_release'}
    
    # Arcs
    net.input_arcs = {
        'T1_get': ['P1_wait', 'Resource_free'],
        'T1_release': ['P1_use'],
        'T2_get': ['P2_wait', 'Resource_free'],
        'T2_release': ['P2_use']
    }
    net.output_arcs = {
        'T1_get': ['P1_use'],
        'T1_release': ['P1_wait', 'Resource_free'],
        'T2_get': ['P2_use'],
        'T2_release': ['P2_wait', 'Resource_free']
    }
    return net

def get_state_bdd(bdd: _bdd.BDD, 
                  place_order: List[str], 
                  state_dict: Dict[str, int], 
                  primed: bool = False) -> _bdd.Function:
    """Tạo một BDD (dưới dạng minterm) cho một trạng thái cụ thể."""
    node = bdd.true
    for p_name in place_order:
        p_val = state_dict.get(p_name, 0) # Mặc định là 0
        var_name = _sanitize(p_name)
        if primed:
            var_name = _prime_name(var_name)
        
        var = bdd.var(var_name)
        node &= var if p_val else ~var
    return node

def test_encoding():
    """
    Hàm test chính cho BDD_symbolic.py
    """
    print("--- Bắt đầu Test BDD Symbolic Encoding ---")
    
    # 1. Setup Net
    net = setup_mutex_net()
    place_order_sorted = sorted(net.places.keys())
    print(f"Test Net setup: {len(net.places)} places, {len(net.transitions)} transitions.")
    print(f"Place order (alphabetical): {place_order_sorted}")
    
    # 2. Build Encoding (Đây là hàm bạn viết)
    encoding = build_encoding_from_net(net)
    bdd = encoding.bdd
    print("build_encoding_from_net() đã chạy xong.")
    
    # Lấy các trạng thái M0, M1, M2 để test
    m0_dict = {'P1_wait': 1, 'P2_wait': 1, 'Resource_free': 1}
    m1_dict = {'P1_use': 1, 'P2_wait': 1} 
    m2_dict = {'P2_use': 1, 'P1_wait': 1}
    
    bdd_m0_x = get_state_bdd(bdd, place_order_sorted, m0_dict, primed=False)
    bdd_m1_x = get_state_bdd(bdd, place_order_sorted, m1_dict, primed=False)
    bdd_m2_x = get_state_bdd(bdd, place_order_sorted, m2_dict, primed=False)

    # --- TEST 1: Initial Marking (I(x)) ---
    print("\n[Test 1: Initial Marking I(x)]")
    init_count = encoding.init.count(len(encoding.x_vars)) # Sửa lỗi
    assert init_count == 1, f"Lỗi: init.count() phải là 1, nhưng lại là {init_count}"
    print("  PASSED: init.count() == 1")
    
    assert encoding.init == bdd_m0_x, "Lỗi: BDD init không khớp với M0"
    print(f"  PASSED: BDD init đại diện đúng cho M0")

    # --- TEST 2: Transition Relation R(x,x') ---
    print("\n[Test 2: First Image (Image(M0))]")
    print("  Đang tính Image(M0) = (I & R).exist(X)...")
    
    image_over_x_prime = bdd.exist(encoding.x_vars, encoding.init & encoding.relation)
    image_count = image_over_x_prime.count(len(encoding.xprime_vars)) # Sửa lỗi
    
    assert image_count == 2, f"Lỗi: Image(M0) count phải là 2, nhưng lại là {image_count}"
    print(f"  PASSED: Image(M0) count == 2")
    
    bdd_m1_prime = get_state_bdd(bdd, place_order_sorted, m1_dict, primed=True)
    bdd_m2_prime = get_state_bdd(bdd, place_order_sorted, m2_dict, primed=True)
    expected_image = bdd_m1_prime | bdd_m2_prime
    
    assert image_over_x_prime == expected_image, "Lỗi: Image(M0) không phải là {M1, M2}"
    print("  PASSED: Image(M0) == {M1, M2}")
    
    # --- [TEST MỚI 1] ---
    print("\n[Test 3: Second Image (Image({M1, M2}))]")
    print("  Đang tính Image(M1 | M2) ...")
    
    # R1 là BDD của {M1, M2} trên các biến X (không prime)
    R1 = bdd_m1_x | bdd_m2_x
    
    # Tính ảnh
    image_2_prime = bdd.exist(encoding.x_vars, R1 & encoding.relation)
    image_2_count = image_2_prime.count(len(encoding.xprime_vars))
    
    assert image_2_count == 1, f"Lỗi: Image(M1|M2) count phải là 1, nhưng lại là {image_2_count}"
    print(f"  PASSED: Image(M1|M2) count == 1")
    
    # Kết quả phải là M0 (trên biến x_prime)
    bdd_m0_prime = get_state_bdd(bdd, place_order_sorted, m0_dict, primed=True)
    assert image_2_prime == bdd_m0_prime, "Lỗi: Image(M1|M2) không phải là {M0}"
    print("  PASSED: Image(M1|M2) == {M0}")
    
    # --- [TEST MỚI 2] ---
    print("\n[Test 4: Full Fixed-Point Algorithm]")
    print("  Đang chạy vòng lặp fixed-point...")
    
    R = encoding.init
    R_old = bdd.false
    
    # --- SỬA LỖI 1 ---
    # Tạo map cho bdd.let(): {tên_biến_x': nút_biến_x}
    # Ví dụ: {'P1_use_p': bdd.var('P1_use'), ...}
    rename_map = {
        p_prime: bdd.var(p) 
        for p_prime, p in zip(encoding.xprime_vars, encoding.x_vars)
    }
    
    while R != R_old:
        R_old = R
        # Image(R) = (R(x) & R(x,x')).exist(x)
        Image_prime = bdd.exist(encoding.x_vars, R_old & encoding.relation)
        
        # --- SỬA LỖI 2 ---
        # Đổi tên Image(x') thành Image(x) bằng bdd.let()
        Image_x = bdd.let(rename_map, Image_prime)
        
        # R = R_old | Image(R)
        R = R_old | Image_x
        
    print("  ... Fixed-point đã hội tụ.")
    
    total_states = R.count(len(encoding.x_vars))
    assert total_states == 3, f"Lỗi: Full reachable set phải là 3, nhưng lại là {total_states}"
    print(f"  PASSED: Tổng số trạng thái có thể đạt được là 3")

    # BDD kết quả (R) phải là M0 | M1 | M2
    expected_full_set = bdd_m0_x | bdd_m1_x | bdd_m2_x
    assert R == expected_full_set, "Lỗi: BDD R không khớp với {M0, M1, M2}"
    print("  PASSED: BDD R == {M0, M1, M2}")
    
    
    print("\n--- TẤT CẢ TEST ĐÃ PASSED ---")

if __name__ == "__main__":
    try:
        test_encoding()
    except AssertionError as e:
        print(f"\n*** TEST FAILED ***\n{e}")
        sys.exit(1)