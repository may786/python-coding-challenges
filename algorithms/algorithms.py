from collections import deque
import heapq
class MinStack:
 def __init__(self):self.items=[]
 def push(self,x):self.items.append((x,min(x,self.items[-1][1]) if self.items else x))
 def pop(self):return self.items.pop()[0]
 def minimum(self):return self.items[-1][1]
def bfs(graph,start):
 seen={start};queue=deque([start]);out=[]
 while queue:
    node=queue.popleft();out.append(node)
    for nxt in graph.get(node,[]):
     if nxt not in seen:seen.add(nxt);queue.append(nxt)
 return out
def dijkstra(graph,start):
 dist={start:0};heap=[(0,start)]
 while heap:
    cost,node=heapq.heappop(heap)
    if cost!=dist[node]:continue
    for nxt,w in graph.get(node,[]):
     if w<0:raise ValueError('negative edge')
     alt=cost+w
     if alt<dist.get(nxt,float('inf')):dist[nxt]=alt;heapq.heappush(heap,(alt,nxt))
 return dist
def merge_sort(a):
 if len(a)<2:return list(a)
 l=merge_sort(a[:len(a)//2]);r=merge_sort(a[len(a)//2:]);i=j=0;out=[]
 while i<len(l) and j<len(r):
    if l[i]<=r[j]:out.append(l[i]);i+=1
    else:out.append(r[j]);j+=1
 return out+l[i:]+r[j:]
def top_k(values,k):
 if k<0:raise ValueError('negative k')
 return heapq.nlargest(k,values)
def two_sum(values,target):
 seen={}
 for i,x in enumerate(values):
    if target-x in seen:return (seen[target-x],i)
    seen[x]=i
 return None

class DisjointSet:
    """Union by size with path compression."""
    def __init__(self, nodes):
        self.parent = {node: node for node in nodes}
        self.size = {node: 1 for node in self.parent}

    def find(self, node):
        if node not in self.parent:
            raise KeyError(node)
        root = node
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[node] != node:
            next_node = self.parent[node]
            self.parent[node] = root
            node = next_node
        return root

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        if self.size[a] < self.size[b]:
            a, b = b, a
        self.parent[b] = a
        self.size[a] += self.size[b]
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)


def topological_sort(graph):
    """Kahn's algorithm; includes vertices appearing only as dependencies."""
    edges = {node: list(dict.fromkeys(children)) for node, children in graph.items()}
    indegree = {node: 0 for node in edges}
    for children in edges.values():
        for child in children:
            indegree[child] = indegree.get(child, 0) + 1
    queue = deque(node for node, count in indegree.items() if count == 0)
    ordered = []
    while queue:
        node = queue.popleft()
        ordered.append(node)
        for child in edges.get(node, []):
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if len(ordered) != len(indegree):
        raise ValueError('Dependency cycle')
    return ordered


class LruCache:
    """Fixed-capacity in-memory cache, most-recently-used keys retained."""
    def __init__(self, capacity):
        from collections import OrderedDict
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise ValueError('Capacity must be positive')
        self.capacity = capacity
        self.items = OrderedDict()

    def get(self, key):
        if key not in self.items:
            raise KeyError(key)
        self.items.move_to_end(key)
        return self.items[key]

    def put(self, key, value):
        self.items[key] = value
        self.items.move_to_end(key)
        if len(self.items) > self.capacity:
            self.items.popitem(last=False)
