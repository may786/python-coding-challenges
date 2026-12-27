from collections import Counter, defaultdict
from datetime import date
def most_common_words(text, n):
    import re
    return Counter(re.findall(r'[a-z0-9]+', text.lower())).most_common(n)
def missing_number(values):
    n=len(values)
    if len(set(values))!=n or any(x<0 or x>n for x in values): raise ValueError('expected unique values 0..n')
    return n*(n+1)//2-sum(values)
def rolling_average(values, window):
    if window<1: raise ValueError('positive window required')
    total=0; result=[]
    for i,v in enumerate(values):
        total+=v
        if i>=window: total-=values[i-window]
        if i>=window-1: result.append(total/window)
    return result
def group_orders(rows):
    totals=defaultdict(int)
    for order in rows: totals[order['customer']]+=order['cents']
    return dict(totals)
def is_balanced(text):
    stack=[]; pairs={')':'(',']':'[','}':'{'}
    for ch in text:
        if ch in pairs.values(): stack.append(ch)
        elif ch in pairs and (not stack or stack.pop()!=pairs[ch]): return False
    return not stack
def days_between(start, end):
    return (date.fromisoformat(end)-date.fromisoformat(start)).days
def transpose(matrix):
    if not matrix: return []
    if any(len(row)!=len(matrix[0]) for row in matrix): raise ValueError('ragged matrix')
    return [list(x) for x in zip(*matrix)]
def longest_unique(text):
    seen={};start=best=0
    for i,ch in enumerate(text):
        start=max(start,seen.get(ch,-1)+1);seen[ch]=i;best=max(best,i-start+1)
    return best
