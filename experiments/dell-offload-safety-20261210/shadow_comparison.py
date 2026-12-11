"""Semantic shadow reporting1.1.0; never authorizes publication or changes a scoring threshold."""
import json,math
def differences(left,right,path=''):
 categorical=[];numeric=[]
 def walk(a,b,p):
  if isinstance(a,str)and isinstance(b,str):
   try:x=json.loads(a);y=json.loads(b)
   except(ValueError,TypeError):pass
   else:
    if isinstance(x,(dict,list))and isinstance(y,type(x)):walk(x,y,p+'(json)');return
  if type(a)is not type(b):categorical.append(p+':type');return
  if isinstance(a,dict):
   if a.keys()!=b.keys():categorical.append(p+':keys');return
   for k in a:walk(a[k],b[k],p+'/'+str(k))
  elif isinstance(a,list):
   if len(a)!=len(b):categorical.append(p+':length');return
   for i,(x,y)in enumerate(zip(a,b)):walk(x,y,p+'/'+str(i))
  elif isinstance(a,float):
   if not(math.isfinite(a)and math.isfinite(b)):categorical.append(p+':nonfinite')
   elif a!=b:numeric.append(dict(path=p,absolute_difference=abs(a-b)))
  elif a!=b:categorical.append(p)
 walk(left,right,path)
 return dict(categorical_differences=categorical,numeric_differences=numeric,maximum_absolute_difference=max([r['absolute_difference']for r in numeric]+[0]),all_nonfloating_values_and_order_exact=not categorical)
