# Evaluation

Static analyzers only; the AI reviewer has not been measured.
The 13 cases are small and hand-written, so these figures do not predict real-world accuracy.
A finding counts as correct when it lands on a buggy line. Cost per review is not measured.

```
shell              expected=[4] flagged=[4]
eval               expected=[2] flagged=[2]
yaml               expected=[4] flagged=[4]
mutable_default    expected=[1] flagged=[1]
undefined          expected=[2] flagged=[2]
sql                expected=[2] flagged=[2]
off_by_one         expected=[2] flagged=[]
zero_division      expected=[2] flagged=[]
wrong_logic        expected=[2] flagged=[]
path_traversal     expected=[2] flagged=[]
clean_add          expected=[] flagged=[]
clean_query        expected=[] flagged=[]
clean_subprocess   expected=[] flagged=[1, 4]

Line-level precision: 6/8 = 75%
Line-level recall: 6/10 = 60%
Clean cases flagged: 1/3
Seconds per case: 0.19
```
