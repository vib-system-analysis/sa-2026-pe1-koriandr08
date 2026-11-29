#!/usr/bin/env python3
"""Лаба 4. Граф связей PetID: матрица смежности -> расчёт -> точка отказа.

Источник правды — adjacency_matrix.csv (строка = откуда, столбец = куда).
nodes.csv и edges.csv описывают вершины и то, что идёт по каждой связи.
Добавили элемент в систему? Допишите строку/столбец в матрицу, строку в nodes.csv
и связи в edges.csv — и просто перезапустите скрипт.

Запуск:  python analyze_graph.py            (считает и рисует graph.png)
         python analyze_graph.py --no-draw  (только расчёт)
"""
import argparse
import csv
import sys
import textwrap
from pathlib import Path

import networkx as nx

HERE = Path(__file__).parent

# Что считаем «целью системы» (из лабы 1: вернуть кота хозяину).
# Информация идёт по связям этих типов:
INFO_TYPES = {"данные", "команды", "люди"}
# Кот физически едет только по связям этого типа:
ANIMAL_TYPES = {"животное"}
# Хозяин и нашедший — это те, ради кого система существует, а не её «детали».
ENDPOINTS = {"Owner", "Finder"}
# Допущение из лаб 2 и 3: идентификацию и сопоставление «потерян/найден» делают
# только волонтёры вручную, инструментов у них нет. Поэтому заявки хозяина и
# нашедшего должны доходить до волонтёров, а результат — возвращаться хозяину.
MATCHER = "Volunteers"

TYPE_COLORS = {
    "данные": "#2b6cb0",
    "команды": "#d69e2e",
    "животное": "#c53030",
    "люди": "#2f855a",
    "воздействие": "#718096",
}


# ---------- загрузка и проверка данных ----------
def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def load_graph():
    nodes = {r["id"]: r for r in csv.DictReader(open(HERE / "nodes.csv", encoding="utf-8"))}
    rows = read_csv(HERE / "adjacency_matrix.csv")
    header = rows[0][1:]
    problems = []

    if [r[0] for r in rows[1:]] != header:
        problems.append("порядок строк матрицы не совпадает с порядком столбцов")
    for nid in header:
        if nid not in nodes:
            problems.append(f"вершина {nid} есть в матрице, но нет в nodes.csv")

    G = nx.DiGraph()
    for nid in header:
        if nid in nodes:
            G.add_node(nid, label=nodes[nid]["label"], inside=nodes[nid]["inside"] == "yes")
    for r in rows[1:]:
        for dst, v in zip(header, r[1:]):
            if v.strip() == "1":
                G.add_edge(r[0], dst, type="?", what="")

    seen = set()
    for r in csv.DictReader(open(HERE / "edges.csv", encoding="utf-8")):
        e = (r["from"], r["to"])
        seen.add(e)
        if G.has_edge(*e):
            G.edges[e].update(type=r["type"], what=r["what"])
        else:
            problems.append(f"связь {e[0]}->{e[1]} есть в edges.csv, но в матрице стоит 0")
    for e in G.edges:
        if e not in seen:
            problems.append(f"связь {e[0]}->{e[1]} есть в матрице, но не описана в edges.csv")

    if problems:
        print("ОШИБКИ В ДАННЫХ:\n  " + "\n  ".join(problems))
        sys.exit(1)
    return G


# ---------- расчёты ----------
def lab(G, n):
    return G.nodes[n]["label"]


def typed_subgraph(G, types):
    H = nx.DiGraph()
    H.add_nodes_from(G.nodes)
    H.add_edges_from((u, v) for u, v, d in G.edges(data=True) if d["type"] in types)
    return H


def reachable(H, a, b):
    return a in H and b in H and nx.has_path(H, a, b)


def functions(G):
    """Четыре условия, при которых система делает то, ради чего существует."""
    info = typed_subgraph(G, INFO_TYPES)
    animal = typed_subgraph(G, ANIMAL_TYPES)
    return {
        "хозяин→нашедший (инфо)": reachable(info, "Owner", "Finder"),
        "нашедший→хозяин (инфо)": reachable(info, "Finder", "Owner"),
        "кот нашедший→хозяин": reachable(animal, "Finder", "Owner"),
        "сопоставление": (reachable(info, "Owner", MATCHER)
                          and reachable(info, "Finder", MATCHER)
                          and reachable(info, MATCHER, "Owner")),
    }


def structure(G):
    n = G.number_of_nodes()
    lengths = dict(nx.all_pairs_shortest_path_length(G))
    pairs = sum(len(d) - 1 for d in lengths.values())
    # среднюю длину считаем по парам u != v
    dist = [x for u, d in lengths.items() for v, x in d.items() if u != v]
    avg = sum(dist) / len(dist) if dist else float("nan")
    return {
        "n": n,
        "m": G.number_of_edges(),
        "components": nx.number_weakly_connected_components(G),
        "reach_pairs": pairs,
        "all_pairs": n * (n - 1),
        "avg_path": avg,
    }


def mark(x):
    return "да " if x else "НЕТ"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-draw", action="store_true")
    args = ap.parse_args()

    G = load_graph()
    base = structure(G)
    print(f"Вершин: {base['n']}, связей: {base['m']}, слабых компонент: {base['components']}")
    print(f"Достижимых упорядоченных пар: {base['reach_pairs']} из {base['all_pairs']}, "
          f"средняя длина кратчайшего пути: {base['avg_path']:.2f}\n")

    # 1. Степени вершин (то же, что СУММ по строке/столбцу матрицы)
    print("1. СТЕПЕНИ ВЕРШИН (исходящая = сумма строки, входящая = сумма столбца)")
    print(f"{'вершина':28}{'исх':>5}{'вх':>5}{'всего':>7}")
    for n in sorted(G, key=lambda x: -(G.in_degree(x) + G.out_degree(x))):
        print(f"{lab(G, n):28}{G.out_degree(n):>5}{G.in_degree(n):>5}{G.in_degree(n) + G.out_degree(n):>7}")

    # 2. Посредническая центральность: через кого идёт больше всего кратчайших путей
    print("\n2. ЦЕНТРАЛЬНОСТЬ ПО ПОСРЕДНИЧЕСТВУ (доля кратчайших путей через вершину)")
    bc = nx.betweenness_centrality(G, normalized=True)
    for n, v in sorted(bc.items(), key=lambda x: -x[1]):
        print(f"{lab(G, n):28}{v:6.3f}")

    # 3. Кратчайшие пути по смыслу системы
    print("\n3. КРАТЧАЙШИЕ ПУТИ ПО СМЫСЛУ СИСТЕМЫ")
    info = typed_subgraph(G, INFO_TYPES)
    animal = typed_subgraph(G, ANIMAL_TYPES)
    for title, H, a, b in [
        ("Информация хозяин → нашедший", info, "Owner", "Finder"),
        ("Информация нашедший → хозяин", info, "Finder", "Owner"),
        ("Кот нашедший → хозяин", animal, "Finder", "Owner"),
    ]:
        if reachable(H, a, b):
            paths = list(nx.all_shortest_paths(H, a, b))
            for p in paths:
                print(f"  {title}: {' → '.join(lab(G, x) for x in p)}  ({len(p) - 1} шаг.)")
        else:
            print(f"  {title}: пути нет")

    # 4. Выпадение каждой вершины
    print("\n4. ВЫПАДЕНИЕ ВЕРШИНЫ (убираем строку и столбец из матрицы и пересчитываем)")
    head = f"{'убрали':26}{'компон.':>8}{'пар':>6}{'ср.путь':>9}  " + "  ".join(functions(G).keys())
    print(head)
    failures = []
    for n in G:
        H = G.copy()
        H.remove_node(n)
        s = structure(H)
        f = functions(H)
        line = (f"{lab(G, n):26}{s['components']:>8}{s['reach_pairs']:>6}{s['avg_path']:>9.2f}  "
                + "  ".join(f"{mark(v):^{len(k)}}" for k, v in f.items()))
        broken = [k for k, v in f.items() if not v]
        if broken and n not in ENDPOINTS:
            line += "  <== ТОЧКА ОТКАЗА"
            failures.append((n, broken))
        elif n in ENDPOINTS:
            line += "  (участник цели, не считаем)"
        print(line)

    # 5. Пары: проверяем дублирование каналов
    print("\n5. ВЫПАДЕНИЕ ПАРЫ ВЕРШИН (где система держится на дублях)")
    inner = [n for n in G if n not in ENDPOINTS]
    from itertools import combinations
    pair_fail = []
    for a, b in combinations(inner, 2):
        H = G.copy()
        H.remove_nodes_from([a, b])
        broken = [k for k, v in functions(H).items() if not v]
        if broken and not any(x in {n for n, _ in failures} for x in (a, b)):
            pair_fail.append((a, b, broken))
    for a, b, broken in pair_fail:
        print(f"  без «{lab(G, a)}» и «{lab(G, b)}» не работает: {', '.join(broken)}")
    if not pair_fail:
        print("  новых отказов пара не даёт")

    # Итог
    print("\nИТОГ")
    if failures:
        for n, broken in failures:
            print(f"  Точка отказа: {lab(G, n)} — пропадает: {', '.join(broken)}")
    else:
        print("  Одиночной точки отказа среди внутренних вершин нет.")
    top = max((n for n in bc if n not in ENDPOINTS), key=bc.get)
    print(f"  Главный посредник по центральности: {lab(G, top)} ({bc[top]:.3f})")

    if not args.no_draw:
        draw(G, HERE / "graph.png")
        print("\nГраф нарисован: graph.png")


def draw(G, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    pos = nx.spring_layout(G.to_undirected(), seed=7, k=1.5, iterations=200)
    fig, ax = plt.subplots(figsize=(14, 10))
    node_colors = ["#bee3f8" if G.nodes[n]["inside"] else "#e2e8f0" for n in G]
    nx.draw_networkx_nodes(G, pos, node_color=node_colors, edgecolors="#2d3748",
                           node_size=4400, ax=ax)
    nx.draw_networkx_labels(G, pos, ax=ax, font_size=8,
                            labels={n: textwrap.fill(G.nodes[n]["label"], 14) for n in G})
    for t, color in TYPE_COLORS.items():
        edges = [(u, v) for u, v, d in G.edges(data=True) if d["type"] == t]
        if edges:
            nx.draw_networkx_edges(G, pos, edgelist=edges, edge_color=color, width=1.8,
                                   arrows=True, arrowstyle="-|>", arrowsize=18,
                                   connectionstyle="arc3,rad=0.15", node_size=4400, ax=ax)
    handles = [Line2D([0], [0], color=c, lw=2.5, label=t) for t, c in TYPE_COLORS.items()]
    ax.legend(handles=handles, title="Что идёт по связи", loc="upper left")
    ax.set_title("PetID: граф связей (синие вершины — внутри системы, серые — внешняя среда)")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=150)


if __name__ == "__main__":
    main()
