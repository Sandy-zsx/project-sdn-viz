from collections import Counter
import networkx as nx
import numpy as np
import random

def scenario(name="six", n=12, seed=42, route="spf"):
    if name=="campus":
        # 1 core, 2 teaching, 3 dormitory, 4 servers, 5 alternate aggregation
        return build([1,2,3,4,5],[(1,2),(1,3),(1,4),(2,5),(3,5),(4,5)],
                     [[3,1,4],[3,1,4],[3,1,2],[2,1,4],[2,1,3],[4,1,3]],
                     [900,80,35,100,40,60])
    if name=="trap":
        return build([1,2,3],[(1,2),(2,3)],[[1,2],[2,3],[2,1]],[50,30,40])
    rng=random.Random(seed)
    if name in ("six","three","same"):
        paths=[[1,2],[1,2,3],[1,2,3,4],[2,3],[2,3,4],[3,4]] if name=="six" else [[1,2],[1,2,3],[2,3]]
        if name=="same": paths.append([1,2,3])
        values=[50,50,40,30,60,80][:len(paths)]
        graph=nx.path_graph(range(1,max(map(max,paths))+1))
    else:
        graph={"grid":nx.convert_node_labels_to_integers(nx.grid_2d_graph(4,4),1),
               "ring":nx.cycle_graph(range(1,9)), "star":nx.star_graph(range(1,9)),
               "barbell":nx.convert_node_labels_to_integers(nx.barbell_graph(4,0),1)}[name]
        net=nx.minimum_spanning_tree(graph) if route=="mst" else graph.copy()
        paths=[];values=[];load=Counter()
        for i in range(n):
            a,b=rng.sample(list(net),2)
            path=nx.shortest_path(net,a,b,weight=(lambda a,b,d:1+load[a,b]/100) if route=="weighted" else None)
            paths.append(path);values.append(rng.randint(10,100))
            for e in zip(path,path[1:]):load[e]+=values[-1]
    return build(list(graph),list(graph.edges),paths,values)

def build(nodes,links,paths,values):
    edges=list(dict.fromkeys(e for p in paths for e in zip(p,p[1:])))
    graph=nx.Graph(links)
    assert all(len(p)>=2 and nx.is_simple_path(graph,p) for p in paths)
    A=np.array([[int(e in list(zip(p,p[1:]))) for p in paths] for e in edges],float)
    flows=[dict(id=f'f{i+1}',path=p,tuple=[f'10.0.0.{p[0]}',f'10.0.0.{p[-1]}',30000+i,5001+i,'UDP']) for i,p in enumerate(paths)]
    return dict(nodes=nodes,links=links,flows=flows,od=dict(Counter(f'{p[0]}→{p[-1]}' for p in paths)),edges=edges,A=A.tolist(),truth=values,y=(A@values).tolist())
