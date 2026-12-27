import unittest
from challenges import *
class Challenges(unittest.TestCase):
    def test_words(self): self.assertEqual(most_common_words('Hello hello world!',1),[('hello',2)])
    def test_missing(self): self.assertEqual(missing_number([3,0,1]),2)
    def test_invalid_missing(self):
        with self.assertRaises(ValueError): missing_number([1,1])
    def test_rolling(self): self.assertEqual(rolling_average([2,4,6],2),[3,5])
    def test_group(self): self.assertEqual(group_orders([{'customer':'A','cents':3},{'customer':'A','cents':4}]),{'A':7})
    def test_brackets(self): self.assertTrue(is_balanced('x([{}])'));self.assertFalse(is_balanced('([)]'))
    def test_dates(self): self.assertEqual(days_between('2024-02-28','2024-03-01'),2)
    def test_transpose(self): self.assertEqual(transpose([[1,2],[3,4]]),[[1,3],[2,4]])
    def test_unique(self): self.assertEqual(longest_unique('abcca'),3)
if __name__=='__main__': unittest.main()
