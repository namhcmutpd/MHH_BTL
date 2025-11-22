# src/tests/test_encode_A.py
from dd import autoref as _bdd

from src.parser.pnml_parser import parse_pnml
from .BDD_symbolic import build_encoding_from_net, BDDEncoding


def print_encoding(enc: BDDEncoding) -> None:
    bdd = enc.bdd

    print("=== BDD ENCODING (Person A) ===")
    print("Places (order):", enc.place_order)
    print("x vars        :", enc.x_vars)
    print("x' vars       :", enc.xprime_vars)
    print("I(x) as expr  :", bdd.to_expr(enc.init))

    print("\n--- R(x, x') summary ---")
    print("R node count  :", len(enc.relation))
    print("R support vars:", sorted(bdd.support(enc.relation)))

    # Thử in toàn bộ công thức R(x,x') (chỉ phù hợp net nhỏ)
    print("\nR(x,x') as expr:")
    try:
        expr = bdd.to_expr(enc.relation)
        print(expr)
    except Exception as e:
        print(f"(cannot stringify relation: {e})")

    # Tùy chọn: ghi DOT để xem đồ thị BDD (mở bằng Graphviz)
    try:
        # Một số phiên bản hỗ trợ dump trực tiếp
        bdd.dump(enc.relation, "relation.dot")   # tạo file ở cwd
        print("\n[Saved Graphviz DOT: relation.dot]")
    except Exception:
        pass


def main(pnml_path: str) -> None:
    net = parse_pnml(pnml_path)
    enc = build_encoding_from_net(net)
    print_encoding(enc)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Test Person-A encoding and print R(x,x')")
    ap.add_argument("pnml", help="Path to PNML file")
    args = ap.parse_args()
    main(args.pnml)