import unittest
from algorithms import *
class Algorithms(unittest.TestCase):
 def test_stack(self):
    s=MinStack();s.push(3);s.push(1);s.push(2);self.assertEqual(s.minimum(),1);s.pop();s.pop();self.assertEqual(s.minimum(),3)
 def test_bfs(self):self.assertEqual(bfs({'a':['b','c'],'b':['c']},'a'),['a','b','c'])
 def test_dijkstra(self):self.assertEqual(dijkstra({'a':[('b',3),('c',1)],'c':[('b',1)]},'a'),{'a':0,'c':1,'b':2})
 def test_sort(self):self.assertEqual(merge_sort([3,1,3,2]),[1,2,3,3])
 def test_top(self):self.assertEqual(top_k([1,8,5],2),[8,5])
 def test_two(self):self.assertEqual(two_sum([7,1,4],5),(1,2))
class AdvancedAlgorithms(unittest.TestCase):
 def test_union_connectivity(self):
    d=DisjointSet(['a','b','c','d']);self.assertTrue(d.union('a','b'));self.assertTrue(d.union('c','d'));self.assertTrue(d.union('b','d'));self.assertTrue(d.connected('a','c'));self.assertFalse(d.union('a','d'))
 def test_union_unknown(self):
    d=DisjointSet(['a']);self.assertRaises(KeyError,d.find,'x')
 def test_topological_dependencies(self):
    result=topological_sort({'prepare':['build','build'],'build':['test'],'lint':['test']})
    self.assertEqual(set(result),{'prepare','build','lint','test'})
    self.assertLess(result.index('prepare'),result.index('build'));self.assertLess(result.index('build'),result.index('test'));self.assertLess(result.index('lint'),result.index('test'))
 def test_topological_cycle(self):
    self.assertRaisesRegex(ValueError,'cycle',topological_sort,{'a':['b'],'b':['a']});self.assertEqual(topological_sort({}),[])
 def test_lru_eviction_and_refresh(self):
    c=LruCache(2);c.put('a',1);c.put('b',2);self.assertEqual(c.get('a'),1);c.put('c',3);self.assertRaises(KeyError,c.get,'b');c.put('a',4);self.assertEqual(c.get('a'),4);self.assertEqual(c.get('c'),3)
 def test_lru_capacity(self):
    self.assertRaises(ValueError,LruCache,0);self.assertRaises(ValueError,LruCache,True)

if __name__=='__main__':unittest.main()
